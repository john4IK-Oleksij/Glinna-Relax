"""Authentication, User Cabinet, Manager Cabinet, 15-min OTP Reset, and GDPR Deletion."""

from __future__ import annotations

from typing import Any

from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.views import LoginView, LogoutView, PasswordChangeView
from django.core.exceptions import ValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import FormView, TemplateView

from reservations.models import EmailOutbox, Reservation

from .forms import (
    GuestProfileUpdateForm,
    GuestRegistrationForm,
    OTPRequestForm,
    OTPVerifyResetForm,
)
from .mixins import OwnerRequiredMixin
from .models import PasswordResetOTP, UserProfile

User = get_user_model()


class GuestLoginView(LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def get_success_url(self) -> str:
        user = self.request.user
        if user.is_superuser:
            return "/backstage/"
        UserProfile.objects.get_or_create(user=user)
        if self.request.session.get("pending_booking"):
            return str(reverse_lazy("reservations:booking"))
        return str(reverse_lazy("catalog:home"))

    def form_valid(self, form: Any) -> HttpResponse:
        response = super().form_valid(form)
        messages.success(self.request, "Zalogowano pomyślnie.")
        return response


class GuestLogoutView(LogoutView):
    """POST-only logout with CSRF protection."""

    http_method_names = ["post"]
    next_page = reverse_lazy("catalog:home")


class GuestRegisterView(FormView):
    template_name = "accounts/register.html"
    form_class = GuestRegistrationForm

    def get_success_url(self) -> str:
        if self.request.session.get("pending_booking"):
            return str(reverse_lazy("reservations:booking"))
        return str(reverse_lazy("catalog:home"))

    def form_valid(self, form: GuestRegistrationForm) -> HttpResponse:
        user = form.save()
        login(self.request, user)
        messages.success(self.request, "Konto zostało utworzone. Witamy w Glinnej!")
        return super().form_valid(form)


class GuestCabinetView(LoginRequiredMixin, FormView):
    template_name = "accounts/cabinet.html"
    form_class = GuestProfileUpdateForm
    success_url = reverse_lazy("accounts:cabinet")

    def get_initial(self) -> dict[str, Any]:
        profile, _ = UserProfile.objects.get_or_create(user=self.request.user)
        return {
            "first_name": self.request.user.first_name,
            "last_name": self.request.user.last_name,
            "phone": profile.phone,
        }

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["reservations"] = Reservation.objects.select_related("cabin").filter(
            guest=self.request.user
        )
        return context

    def form_valid(self, form: GuestProfileUpdateForm) -> HttpResponse:
        user = self.request.user
        user.first_name = form.cleaned_data["first_name"]
        user.last_name = form.cleaned_data["last_name"]
        user.save(update_fields=["first_name", "last_name"])
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.phone = form.cleaned_data["phone"]
        profile.save(update_fields=["phone"])
        messages.success(self.request, "Dane profilu zostały zapisane.")
        return super().form_valid(form)


class UserPasswordChangeView(LoginRequiredMixin, PasswordChangeView):
    template_name = "accounts/password_change.html"
    success_url = reverse_lazy("accounts:cabinet")

    def form_valid(self, form: Any) -> HttpResponse:
        messages.success(self.request, "Hasło zostało pomyślnie zmienione.")
        return super().form_valid(form)


class PasswordResetOTPRequestView(FormView):
    """Issues a 6-digit single-use OTP valid for 15 minutes via EmailOutbox."""

    template_name = "accounts/otp_request.html"
    form_class = OTPRequestForm
    success_url = reverse_lazy("accounts:otp_verify")

    def form_valid(self, form: OTPRequestForm) -> HttpResponse:
        email = form.cleaned_data["email"].strip().lower()
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user is not None:
            from reservations.mailer import process_pending_emails

            _, raw_code = PasswordResetOTP.issue_for_user(user)
            EmailOutbox.objects.create(
                recipient_email=user.email,
                subject="Jednorazowy kod resetu hasła (ważny 15 min) — Glinna",
                body=(
                    f"Twój jednorazowy kod do zmiany hasła: {raw_code}\n\n"
                    "Kod jest ważny przez 15 minut."
                ),
            )
            process_pending_emails(limit=5)
        # Always show neutral message (prevents account enumeration)
        messages.info(
            self.request,
            "Jeśli podany adres email istnieje w systemie, wysłaliśmy 6-cyfrowy kod "
            "(ważny 15 min).",
        )
        return super().form_valid(form)


class PasswordResetOTPVerifyView(FormView):
    """Verifies the 15-min 6-digit OTP and updates the user's password."""

    template_name = "accounts/otp_verify.html"
    form_class = OTPVerifyResetForm
    success_url = reverse_lazy("accounts:login")

    def form_valid(self, form: OTPVerifyResetForm) -> HttpResponse:
        email = form.cleaned_data["email"].strip().lower()
        code = form.cleaned_data["code"].strip()
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        otp = (
            PasswordResetOTP.objects.filter(user=user, is_used=False)
            .order_by("-created_at")
            .first()
            if user
            else None
        )
        if not user or not otp or not otp.is_valid(code):
            if otp and not otp.is_used:
                otp.record_failed_attempt()
            messages.error(self.request, "Kod jest nieprawidłowy lub wygasł (limit 15 minut).")
            return self.form_invalid(form)

        new_password = form.cleaned_data["new_password1"]
        try:
            validate_password(new_password, user=user)
        except ValidationError as exc:
            for err in exc.messages:
                form.add_error("new_password1", err)
            return self.form_invalid(form)

        otp.is_used = True
        otp.save(update_fields=["is_used"])
        user.set_password(new_password)
        user.save(update_fields=["password"])
        messages.success(self.request, "Hasło zostało zmienione. Możesz się zalogować.")
        return super().form_valid(form)


class GuestGDPRDeleteView(LoginRequiredMixin, View):
    """POST-only GDPR anonymization (Manager/Admin cannot self-delete)."""

    http_method_names = ["post"]

    def post(self, request: HttpRequest) -> HttpResponse:
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        if profile.is_manager_or_admin:
            messages.error(
                request,
                "Konto managera lub administratora nie może zostać samodzielnie usunięte.",
            )
            return redirect("accounts:manager_cabinet")
        profile.anonymize_and_deactivate()
        logout(request)
        messages.info(request, "Twoje konto zostało zanonimizowane zgodnie z RODO.")
        return redirect("catalog:home")


class OwnerPortalView(OwnerRequiredMixin, TemplateView):
    """Manager Cabinet (/manager/ & /owner/): reservations + read-only guest directory."""

    template_name = "accounts/owner_portal.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["reservations"] = Reservation.objects.select_related("cabin", "guest").all()[:50]
        return context
