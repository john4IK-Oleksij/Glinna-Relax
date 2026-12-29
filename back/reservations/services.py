"""Authoritative reservation business logic (single source of truth)."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction
from django.utils import timezone, translation

from catalog.models import Addon, Cabin, SeasonPrice

from .models import Reservation

DEPOSIT_RATE = Decimal("0.30")
DEFAULT_HOLD_HOURS = 12


def build_reservation_email_content(res: Reservation, kind: str) -> tuple[str, str]:
    """Returns localized (subject, body) in the reservation's language (pl/de/uk)."""
    lang = (getattr(res, "language", "pl") or "pl")[:2].lower()
    if lang == "de":
        if kind == "pending":
            return (
                f"Vorläufige Reservierungsbestätigung {res.reference_code} — Glinna",
                (
                    f"Guten Tag {res.guest_name},\n\n"
                    f"wir haben Ihre Reservierung für {res.cabin.name} "
                    f"({res.check_in} -> {res.check_out}) erhalten.\n"
                    f"Status: Wartet auf Bestätigung durch den Manager.\n"
                    f"Im Anhang finden Sie Ihren vorläufigen PDF-Gutschein.\n\n"
                    f"Bis bald in Glinna am Buchwald!"
                ),
            )
        if kind == "confirmed":
            return (
                f"Reservierungsbestätigung {res.reference_code} — Glinna",
                (
                    f"Guten Tag {res.guest_name},\n\n"
                    f"Ihre Reservierung für {res.cabin.name} ({res.check_in} -> {res.check_out}) "
                    f"wurde bestätigt. Im Anhang finden Sie Ihren PDF-Gutschein.\n\n"
                    f"Bis bald in Glinna am Buchwald!"
                ),
            )
        return (
            f"Stornierung der Reservierung {res.reference_code} — Glinna",
            (
                f"Guten Tag {res.guest_name},\n\n"
                f"Ihre Reservierung {res.reference_code} wurde storniert."
            ),
        )
    if lang == "uk":
        if kind == "pending":
            return (
                f"Попереднє підтвердження бронювання {res.reference_code} — Glinna",
                (
                    f"Добрий день, {res.guest_name}!\n\n"
                    f"Ми отримали ваше бронювання будиночка {res.cabin.name} "
                    f"({res.check_in} -> {res.check_out}).\n"
                    f"Статус: Очікує підтвердження менеджером.\n"
                    f"У вкладенні надсилаємо попередній PDF-ваучер.\n\n"
                    f"До зустрічі в Glinna біля Букової пущі!"
                ),
            )
        if kind == "confirmed":
            return (
                f"Підтвердження бронювання {res.reference_code} — Glinna",
                (
                    f"Добрий день, {res.guest_name}!\n\n"
                    f"Ваше бронювання будиночка {res.cabin.name} "
                    f"({res.check_in} -> {res.check_out}) "
                    f"підтверджено. У вкладенні надсилаємо ваш PDF-ваучер.\n\n"
                    f"До зустрічі в Glinna біля Букової пущі!"
                ),
            )
        return (
            f"Скасування бронювання {res.reference_code} — Glinna",
            (
                f"Добрий день, {res.guest_name}!\n\n"
                f"Ваше бронювання {res.reference_code} скасовано."
            ),
        )
    # Default: Polish
    if kind == "pending":
        return (
            f"Wstępne potwierdzenie rezerwacji {res.reference_code} — Glinna",
            (
                f"Dzień dobry {res.guest_name},\n\n"
                f"Otrzymaliśmy Twoją rezerwację domku {res.cabin.name} "
                f"({res.check_in} -> {res.check_out}).\n"
                f"Status: Oczekuje na potwierdzenie przez managera.\n"
                f"W załączniku przesyłamy wstępny voucher PDF.\n\n"
                f"Do zobaczenia w Glinnej przy Puszczy Bukowej!"
            ),
        )
    if kind == "confirmed":
        return (
            f"Potwierdzenie rezerwacji {res.reference_code} — Glinna",
            (
                f"Dzień dobry {res.guest_name},\n\n"
                f"Twoja rezerwacja domku {res.cabin.name} ({res.check_in} -> {res.check_out}) "
                f"została potwierdzona. W załączniku przesyłamy voucher PDF.\n\n"
                f"Do zobaczenia w Glinnej przy Puszczy Bukowej!"
            ),
        )
    return (
        f"Anulowanie rezerwacji {res.reference_code} — Glinna",
        (
            f"Dzień dobry {res.guest_name},\n\n"
            f"Twoja rezerwacja {res.reference_code} została anulowana."
        ),
    )


class ReservationDomainError(Exception):
    """Base domain exception for reservation operations."""


class CabinUnavailableError(ReservationDomainError):
    """Raised when a cabin already has an overlapping active reservation."""


class InvalidReservationError(ReservationDomainError):
    """Raised when dates, guest count, or add-ons violate domain rules."""


def _round_pln(amount: Decimal) -> Decimal:
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_reservation_pricing(
    cabin: Cabin,
    check_in: date,
    check_out: date,
    addons: Iterable[Addon] = (),
) -> tuple[Decimal, Decimal]:
    """Calculates (total_price, deposit_amount) in PLN respecting SeasonPrice overrides."""
    if check_out <= check_in:
        raise InvalidReservationError("Data wyjazdu musi być późniejsza niż data przyjazdu.")

    nights = (check_out - check_in).days
    season_prices = list(
        SeasonPrice.objects.filter(
            cabin=cabin,
            start_date__lt=check_out,
            end_date__gte=check_in,
        )
    )

    stay_total = Decimal("0.00")
    for offset in range(nights):
        night_date = check_in + timedelta(days=offset)
        night_price = cabin.base_price_per_night
        for sp in season_prices:
            if sp.start_date <= night_date <= sp.end_date:
                night_price = sp.price_per_night
                break
        stay_total += night_price

    addons_total = Decimal("0.00")
    for addon in addons:
        if addon.pricing_type == Addon.PricingType.PER_NIGHT:
            addons_total += addon.price * nights
        else:
            addons_total += addon.price

    total = _round_pln(stay_total + addons_total)
    deposit = _round_pln(total * DEPOSIT_RATE)
    return total, deposit


def has_overlapping_reservation(cabin: Cabin, check_in: date, check_out: date) -> bool:
    """Returns True if any blocking reservation overlaps [check_in, check_out)."""
    return Reservation.objects.filter(
        cabin=cabin,
        status__in=Reservation.ACTIVE_BLOCKING_STATUSES,
        check_in__lt=check_out,
        check_out__gt=check_in,
    ).exists()


@transaction.atomic
def create_reservation(
    *,
    cabin_id: int,
    check_in: date,
    check_out: date,
    guests_count: int,
    guest_name: str,
    guest_email: str,
    guest_phone: str,
    addon_ids: Iterable[int] = (),
    guest: AbstractBaseUser | None = None,
    created_by_owner: bool = False,
    notes: str = "",
    language: str = "",
) -> Reservation:
    """Atomically locks Cabin row, validates overlap & add-ons, and creates Reservation."""
    if check_out <= check_in:
        raise InvalidReservationError("Data wyjazdu musi być późniejsza niż data przyjazdu.")

    try:
        cabin = Cabin.objects.select_for_update().get(pk=cabin_id, is_active=True)
    except Cabin.DoesNotExist as exc:
        raise InvalidReservationError("Wybrany domek jest niedostępny.") from exc

    if guests_count < 1 or guests_count > cabin.max_guests:
        raise InvalidReservationError(
            f"Maksymalna liczba gości dla domku {cabin.name} to {cabin.max_guests}."
        )

    if has_overlapping_reservation(cabin, check_in, check_out):
        raise CabinUnavailableError(
            f"Domek {cabin.name} jest już zajęty w wybranym terminie."
        )

    selected_addons = list(Addon.objects.filter(pk__in=list(addon_ids), is_active=True))
    for addon in selected_addons:
        if not addon.is_available_for_cabin(cabin):
            raise InvalidReservationError(
                f"Dodatek '{addon.name}' nie jest dostępny dla domku {cabin.name}."
            )

    total_price, deposit_amount = calculate_reservation_pricing(
        cabin=cabin,
        check_in=check_in,
        check_out=check_out,
        addons=selected_addons,
    )

    status = (
        Reservation.Status.CONFIRMED if created_by_owner else Reservation.Status.PENDING
    )
    expires_at = (
        None if created_by_owner else timezone.now() + timedelta(hours=DEFAULT_HOLD_HOURS)
    )

    active_lang = (language or translation.get_language() or "pl")[:2].lower()
    reservation = Reservation.objects.create(
        cabin=cabin,
        guest=guest if (guest and guest.is_authenticated) else None,
        guest_name=guest_name,
        guest_email=guest_email,
        guest_phone=guest_phone,
        check_in=check_in,
        check_out=check_out,
        guests_count=guests_count,
        status=status,
        total_price=total_price,
        deposit_amount=deposit_amount,
        language=active_lang,
        expires_at=expires_at,
        created_by_owner=created_by_owner,
        notes=notes,
    )
    if selected_addons:
        reservation.addons.set(selected_addons)
    return reservation


def expire_pending_reservations() -> int:
    """Transitions expired PENDING reservations to EXPIRED, freeing the dates."""
    now = timezone.now()
    return Reservation.objects.filter(
        status=Reservation.Status.PENDING,
        expires_at__isnull=False,
        expires_at__lte=now,
    ).update(status=Reservation.Status.EXPIRED, updated_at=now)


@transaction.atomic
def confirm_reservation(reservation_id: int) -> Reservation:
    """Confirms a reservation and enqueues the guest confirmation email + PDF voucher."""
    from .mailer import enqueue_reservation_email, process_pending_emails

    res = Reservation.objects.select_for_update().select_related("cabin").get(pk=reservation_id)
    res.status = Reservation.Status.CONFIRMED
    res.expires_at = None
    res.save(update_fields=["status", "expires_at", "updated_at"])

    def _enqueue_and_send() -> None:
        subject, body = build_reservation_email_content(res, "confirmed")
        enqueue_reservation_email(
            reservation=res,
            recipient_email=res.guest_email,
            subject=subject,
            body=body,
            attach_voucher=True,
        )
        if getattr(res, "_auto_send_email", True):
            process_pending_emails(limit=5)

    transaction.on_commit(_enqueue_and_send)
    return res


@transaction.atomic
def cancel_reservation(reservation_id: int) -> Reservation:
    """Cancels a reservation and immediately dispatches a cancellation notice via Brevo."""
    from .mailer import enqueue_reservation_email, process_pending_emails

    res = Reservation.objects.select_for_update().select_related("cabin").get(pk=reservation_id)
    res.status = Reservation.Status.CANCELLED
    res.expires_at = None
    res.save(update_fields=["status", "expires_at", "updated_at"])

    def _enqueue_and_send() -> None:
        subject, body = build_reservation_email_content(res, "cancelled")
        enqueue_reservation_email(
            reservation=res,
            recipient_email=res.guest_email,
            subject=subject,
            body=body,
            attach_voucher=False,
        )
        process_pending_emails(limit=5)

    transaction.on_commit(_enqueue_and_send)
    return res


def cancel_reservation_by_user(reservation_id: int, user_id: int) -> Reservation:
    """Allows user self-cancellation: PENDING anytime; CONFIRMED only >48h before check_in."""
    res = Reservation.objects.select_related("cabin").get(pk=reservation_id, guest_id=user_id)
    if res.status == Reservation.Status.PENDING:
        return cancel_reservation(res.pk)
    if res.status == Reservation.Status.CONFIRMED:
        check_in_dt = timezone.make_aware(
            timezone.datetime.combine(res.check_in, timezone.datetime.min.time())
        )
        if check_in_dt - timezone.now() < timedelta(hours=48):
            raise InvalidReservationError(
                "Rezerwację potwierdzoną można anulować samodzielnie najpóźniej "
                "48 godzin przed przyjazdem. Skontaktuj się z managerem."
            )
        return cancel_reservation(res.pk)
    raise InvalidReservationError("Tej rezerwacji nie można już anulować.")
