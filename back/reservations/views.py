"""Views for interactive territory map booking, availability JSON API, and IDOR-safe detail."""

from __future__ import annotations

from datetime import date
from typing import Any

import stripe
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import Http404, HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.views.generic import DetailView

from accounts.mixins import OwnerRequiredMixin
from accounts.models import UserProfile
from catalog.models import Addon, Cabin

from .models import Reservation
from .payments import (
    PaymentConfigurationError,
    create_stripe_deposit_session,
    handle_stripe_checkout_completed,
)
from .services import (
    CabinUnavailableError,
    InvalidReservationError,
    build_reservation_email_content,
    cancel_reservation,
    cancel_reservation_by_user,
    confirm_reservation,
    create_reservation,
    has_overlapping_reservation,
)
from .voucher import build_booking_voucher_pdf


class AvailabilityAPIView(View):
    """Lightweight JSON endpoint returning per-cabin availability for the territory map."""

    def get(self, request: HttpRequest) -> JsonResponse:
        raw_in = request.GET.get("check_in", "")
        raw_out = request.GET.get("check_out", "")
        try:
            check_in = date.fromisoformat(raw_in)
            check_out = date.fromisoformat(raw_out)
        except ValueError:
            return JsonResponse({"error": "Invalid date format (YYYY-MM-DD)."}, status=400)

        if check_out <= check_in:
            return JsonResponse({"error": "check_out must be after check_in."}, status=400)

        cabins_data = []
        for cabin in Cabin.objects.filter(is_active=True):
            cabins_data.append(
                {
                    "id": cabin.pk,
                    "slug": cabin.slug,
                    "name": cabin.name,
                    "map_pin_id": cabin.map_pin_id or "",
                    "has_private_balia": cabin.has_private_balia,
                    "base_price_per_night": str(cabin.base_price_per_night),
                    "max_guests": cabin.max_guests,
                    "available": not has_overlapping_reservation(cabin, check_in, check_out),
                }
            )
        return JsonResponse({"check_in": raw_in, "check_out": raw_out, "cabins": cabins_data})


class BookingPageView(View):
    """Interactive territory map + manual cabin selection booking page."""

    template_name = "reservations/booking.html"

    def _context(self, error_message: str = "") -> dict[str, Any]:
        return {
            "cabins": Cabin.objects.filter(is_active=True),
            "addons": Addon.objects.filter(is_active=True),
            "error_message": error_message,
        }

    def get(self, request: HttpRequest) -> HttpResponse:
        ctx = self._context()
        ctx["draft"] = request.session.get("pending_booking", {})
        return render(request, self.template_name, ctx)

    def post(self, request: HttpRequest) -> HttpResponse:
        if not request.user.is_authenticated:
            request.session["pending_booking"] = {
                "cabin": request.POST.get("cabin", ""),
                "check_in": request.POST.get("check_in", ""),
                "check_out": request.POST.get("check_out", ""),
                "guests_count": request.POST.get("guests_count", "2"),
                "guest_name": request.POST.get("guest_name", ""),
                "guest_phone": request.POST.get("guest_phone", ""),
                "guest_email": request.POST.get("guest_email", ""),
            }
            messages.info(
                request,
                "Aby potwierdzić rezerwację, zaloguj się lub utwórz konto.",
            )
            return redirect("accounts:login")

        try:
            cabin_id = int(request.POST.get("cabin", "0"))
            guests_count = int(request.POST.get("guests_count", "2"))
            check_in = date.fromisoformat(request.POST.get("check_in", ""))
            check_out = date.fromisoformat(request.POST.get("check_out", ""))
            addon_ids = [int(a) for a in request.POST.getlist("addons") if a.isdigit()]
        except ValueError:
            return render(
                request,
                self.template_name,
                self._context("Nieprawidłowe dane formularza."),
                status=400,
            )

        try:
            reservation = create_reservation(
                cabin_id=cabin_id,
                check_in=check_in,
                check_out=check_out,
                guests_count=guests_count,
                guest_name=request.POST.get("guest_name", "").strip()
                or request.user.get_full_name()
                or request.user.username,
                guest_email=request.POST.get("guest_email", "").strip() or request.user.email,
                guest_phone=request.POST.get("guest_phone", "").strip(),
                addon_ids=addon_ids,
                guest=request.user,
            )
        except CabinUnavailableError as exc:
            return render(request, self.template_name, self._context(str(exc)), status=409)
        except InvalidReservationError as exc:
            return render(request, self.template_name, self._context(str(exc)), status=400)

        request.session.pop("pending_booking", None)
        from .mailer import enqueue_reservation_email, process_pending_emails

        subject, body = build_reservation_email_content(reservation, "pending")
        enqueue_reservation_email(
            reservation=reservation,
            recipient_email=reservation.guest_email,
            subject=subject,
            body=body,
            attach_voucher=True,
        )
        process_pending_emails(limit=5)
        toast_map = {
            "de": (
                f"Reservierung {reservation.reference_code} wurde gesendet und wartet "
                "auf Bestätigung durch den Manager. Prüfen Sie Ihr E-Mail-Postfach!"
            ),
            "uk": (
                f"Бронювання {reservation.reference_code} надіслано та очікує на "
                "підтвердження менеджером. Перевірте вашу пошту!"
            ),
            "pl": (
                f"Rezerwacja {reservation.reference_code} została wysłana i oczekuje na "
                "potwierdzenie przez managera. Sprawdź swoją skrzynkę email!"
            ),
        }
        messages.success(
            request,
            toast_map.get(reservation.language, toast_map["pl"]),
        )
        return redirect("catalog:home")


class ReservationDetailView(LoginRequiredMixin, DetailView):
    """IDOR-protected reservation detail view (only owning Guest, Owner, or Superadmin)."""

    model = Reservation
    template_name = "reservations/detail.html"
    context_object_name = "reservation"
    slug_field = "public_id"
    slug_url_kwarg = "public_id"

    def get_object(self, queryset: Any = None) -> Reservation:
        reservation = super().get_object(queryset)
        profile, _ = UserProfile.objects.get_or_create(user=self.request.user)
        if profile.is_owner_or_admin or reservation.guest_id == self.request.user.pk:
            return reservation
        raise Http404("Rezerwacja nie została znaleziona.")


class ReservationVoucherView(LoginRequiredMixin, View):
    """IDOR-protected PDF voucher download for owning Guest, Owner, or Superadmin."""

    def get(self, request: HttpRequest, public_id: Any) -> HttpResponse:
        try:
            reservation = Reservation.objects.select_related("cabin").get(public_id=public_id)
        except Reservation.DoesNotExist as exc:
            raise Http404("Rezerwacja nie została znaleziona.") from exc

        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        if not (profile.is_owner_or_admin or reservation.guest_id == request.user.pk):
            raise Http404("Rezerwacja nie została znaleziona.")

        pdf_bytes = build_booking_voucher_pdf(reservation)
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = (
            f'attachment; filename="voucher-{reservation.reference_code}.pdf"'
        )
        return response


class UserCancelReservationView(LoginRequiredMixin, View):
    """POST-only user self-cancellation (PENDING anytime, CONFIRMED >48h before check_in)."""

    http_method_names = ["post"]

    def post(self, request: HttpRequest, public_id: Any) -> HttpResponse:
        try:
            res = Reservation.objects.get(public_id=public_id, guest=request.user)
        except Reservation.DoesNotExist as exc:
            raise Http404("Rezerwacja nie została znaleziona.") from exc
        try:
            cancel_reservation_by_user(res.pk, request.user.pk)
            messages.success(request, f"Rezerwacja {res.reference_code} została anulowana.")
        except InvalidReservationError as exc:
            messages.error(request, str(exc))
        return redirect("accounts:cabinet")


class OwnerConfirmReservationView(OwnerRequiredMixin, View):
    """POST-only Owner action to confirm a reservation and queue PDF voucher email."""

    http_method_names = ["post"]

    def post(self, request: HttpRequest, public_id: Any) -> HttpResponse:
        try:
            res = Reservation.objects.get(public_id=public_id)
        except Reservation.DoesNotExist as exc:
            raise Http404("Rezerwacja nie została znaleziona.") from exc
        confirm_reservation(res.pk)
        return redirect("accounts:owner_portal")


class OwnerCancelReservationView(OwnerRequiredMixin, View):
    """POST-only Owner action to cancel a reservation."""

    http_method_names = ["post"]

    def post(self, request: HttpRequest, public_id: Any) -> HttpResponse:
        try:
            res = Reservation.objects.get(public_id=public_id)
        except Reservation.DoesNotExist as exc:
            raise Http404("Rezerwacja nie została znaleziona.") from exc
        cancel_reservation(res.pk)
        return redirect("accounts:owner_portal")


class StartDepositCheckoutView(LoginRequiredMixin, View):
    """POST-only IDOR-protected view initiating Stripe Checkout (BLIK/P24/Card)."""

    http_method_names = ["post"]

    def post(self, request: HttpRequest, public_id: Any) -> HttpResponse:
        try:
            res = Reservation.objects.select_related("cabin").get(public_id=public_id)
        except Reservation.DoesNotExist as exc:
            raise Http404("Rezerwacja nie została znaleziona.") from exc

        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        if not (profile.is_owner_or_admin or res.guest_id == request.user.pk):
            raise Http404("Rezerwacja nie została znaleziona.")

        detail_url = request.build_absolute_uri(
            reverse("reservations:detail", args=[res.public_id])
        )
        try:
            checkout_url = create_stripe_deposit_session(
                reservation=res,
                success_url=f"{detail_url}?paid=1",
                cancel_url=f"{detail_url}?cancelled=1",
            )
        except PaymentConfigurationError as exc:
            return HttpResponse(str(exc), status=503)
        return redirect(checkout_url)


@method_decorator(csrf_exempt, name="dispatch")
class StripeWebhookView(View):
    """Verified Stripe webhook endpoint (strictly requires valid Stripe-Signature)."""

    http_method_names = ["post"]

    def post(self, request: HttpRequest) -> HttpResponse:
        webhook_secret = getattr(settings, "STRIPE_WEBHOOK_SECRET", "")
        sig_header = request.META.get("HTTP_STRIPE_SIGNATURE", "")
        if not webhook_secret or not sig_header:
            return HttpResponse("Missing signature or webhook secret.", status=400)

        try:
            event = stripe.Webhook.construct_event(
                payload=request.body,
                sig_header=sig_header,
                secret=webhook_secret,
            )
        except (ValueError, stripe.SignatureVerificationError):
            return HttpResponse("Invalid Stripe signature.", status=400)

        event_dict = event.to_dict() if hasattr(event, "to_dict") else dict(event)
        if event_dict.get("type") == "checkout.session.completed":
            session_data = event_dict.get("data", {}).get("object", {})
            handle_stripe_checkout_completed(session_data)

        return HttpResponse(status=200)
