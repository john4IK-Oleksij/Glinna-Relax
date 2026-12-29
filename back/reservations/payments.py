"""Stripe Checkout (BLIK, Przelewy24, Cards) & idempotent webhook handling."""

from __future__ import annotations

from typing import Any

import stripe
from django.conf import settings
from django.db import transaction

from .mailer import enqueue_reservation_email
from .models import Reservation


class PaymentConfigurationError(Exception):
    """Raised when Stripe credentials are not configured."""


def create_stripe_deposit_session(
    *,
    reservation: Reservation,
    success_url: str,
    cancel_url: str,
) -> str:
    """Creates a Stripe Checkout Session for the server-calculated deposit in PLN."""
    secret_key = getattr(settings, "STRIPE_SECRET_KEY", "")
    if not secret_key:
        raise PaymentConfigurationError("Płatności online nie są jeszcze skonfigurowane.")

    stripe.api_key = secret_key
    amount_grosze = int(reservation.deposit_amount * 100)
    session = stripe.checkout.Session.create(
        mode="payment",
        payment_method_types=["card", "blik", "p24"],
        currency="pln",
        client_reference_id=str(reservation.public_id),
        customer_email=reservation.guest_email,
        line_items=[
            {
                "price_data": {
                    "currency": "pln",
                    "unit_amount": amount_grosze,
                    "product_data": {
                        "name": (
                            f"Zadatek 30% — {reservation.cabin.name} "
                            f"({reservation.reference_code})"
                        ),
                    },
                },
                "quantity": 1,
            }
        ],
        success_url=success_url,
        cancel_url=cancel_url,
        idempotency_key=f"glinna-dep-{reservation.public_id}",
    )
    reservation.stripe_session_id = str(session.id)
    reservation.save(update_fields=["stripe_session_id", "updated_at"])
    return str(session.url)


@transaction.atomic
def handle_stripe_checkout_completed(session_data: dict[str, Any]) -> bool:
    """Idempotently marks reservation as DEPOSIT_PAID + CONFIRMED and queues PDF voucher."""
    ref_id = session_data.get("client_reference_id")
    if not ref_id:
        return False

    try:
        res = (
            Reservation.objects.select_for_update()
            .select_related("cabin")
            .get(public_id=ref_id)
        )
    except Reservation.DoesNotExist:
        return False

    # Idempotency guard: replay webhook must NOT send duplicate voucher emails
    if res.payment_status in {
        Reservation.PaymentStatus.DEPOSIT_PAID,
        Reservation.PaymentStatus.FULLY_PAID,
    }:
        return False

    # Security invariants: verify actual payment status, currency, amount, and active status
    if session_data.get("payment_status") != "paid":
        return False
    if str(session_data.get("currency", "")).lower() != "pln":
        return False
    expected_grosze = int(res.deposit_amount * 100)
    if session_data.get("amount_total") != expected_grosze:
        return False
    if res.status != Reservation.Status.PENDING:
        return False

    res.payment_status = Reservation.PaymentStatus.DEPOSIT_PAID
    res.status = Reservation.Status.CONFIRMED
    res.expires_at = None
    if session_data.get("id"):
        res.stripe_session_id = str(session_data["id"])
    res.save(
        update_fields=[
            "payment_status",
            "status",
            "expires_at",
            "stripe_session_id",
            "updated_at",
        ]
    )

    transaction.on_commit(
        lambda: enqueue_reservation_email(
            reservation=res,
            recipient_email=res.guest_email,
            subject=f"Potwierdzenie płatności i voucher {res.reference_code} — Glinna",
            body=(
                f"Dzień dobry {res.guest_name},\n\n"
                f"Otrzymaliśmy zadatek ({res.deposit_amount} PLN) za rezerwację "
                f"{res.cabin.name} ({res.check_in} -> {res.check_out}).\n"
                f"W załączniku przesyłamy Twój voucher PDF.\n\n"
                f"Do zobaczenia w Glinnej przy Puszczy Bukowej!"
            ),
            attach_voucher=True,
        )
    )
    return True
