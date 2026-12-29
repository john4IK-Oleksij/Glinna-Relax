"""Reservation model with DB-level date and pricing invariants."""

from __future__ import annotations

import secrets
import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from catalog.models import Addon, Cabin


def generate_reference_code() -> str:
    year = timezone.now().year
    token = secrets.token_hex(2).upper()
    return f"GLN-{year}-{token}"


class Reservation(models.Model):
    """Cabin reservation with UUID public_id, lifecycle states, and add-ons."""

    class Status(models.TextChoices):
        PENDING = "pending", "Oczekuje"
        CONFIRMED = "confirmed", "Potwierdzono"
        COMPLETED = "completed", "Zrealizowano"
        CANCELLED = "cancelled", "Anulowano"
        EXPIRED = "expired", "Wygasła"
        BLOCKED_BY_OWNER = "blocked_by_owner", "Zablokowana przez managera"

    class PaymentStatus(models.TextChoices):
        UNPAID = "unpaid", "Nieopłacona"
        DEPOSIT_PAID = "deposit_paid", "Zadatek opłacony"
        FULLY_PAID = "fully_paid", "Opłacona w całości"
        REFUNDED = "refunded", "Zwrócona"

    ACTIVE_BLOCKING_STATUSES = (
        Status.PENDING,
        Status.CONFIRMED,
        Status.BLOCKED_BY_OWNER,
    )

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    reference_code = models.CharField(
        max_length=24,
        unique=True,
        default=generate_reference_code,
    )
    cabin = models.ForeignKey(
        Cabin,
        on_delete=models.PROTECT,
        related_name="reservations",
    )
    guest = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reservations",
    )
    guest_name = models.CharField(max_length=160)
    guest_email = models.EmailField()
    guest_phone = models.CharField(max_length=32)
    check_in = models.DateField()
    check_out = models.DateField()
    guests_count = models.PositiveSmallIntegerField(default=2, validators=[MinValueValidator(1)])
    addons = models.ManyToManyField(Addon, blank=True, related_name="reservations")
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.PENDING)
    payment_status = models.CharField(
        max_length=24,
        choices=PaymentStatus.choices,
        default=PaymentStatus.UNPAID,
    )
    total_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    deposit_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    stripe_session_id = models.CharField(max_length=255, blank=True)
    language = models.CharField(max_length=5, default="pl")
    expires_at = models.DateTimeField(null=True, blank=True)
    created_by_owner = models.BooleanField(default=False)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Rezerwacja"
        verbose_name_plural = "Rezerwacje"
        constraints = [
            models.CheckConstraint(
                condition=Q(check_out__gt=F("check_in")),
                name="reservation_checkout_gt_checkin",
            ),
            models.CheckConstraint(
                condition=Q(guests_count__gte=1),
                name="reservation_guests_gte_1",
            ),
            models.CheckConstraint(
                condition=Q(total_price__gte=Decimal("0.00")),
                name="reservation_total_non_negative",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.reference_code} ({self.cabin.name}: {self.check_in} -> {self.check_out})"


class EmailOutbox(models.Model):
    """Reliable transactional email queue (supports PDF voucher attachment)."""

    class Status(models.TextChoices):
        PENDING = "pending", "Oczekuje"
        SENT = "sent", "Wysłano"
        FAILED = "failed", "Błąd"

    reservation = models.ForeignKey(
        Reservation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="emails",
    )
    recipient_email = models.EmailField()
    subject = models.CharField(max_length=255)
    body = models.TextField()
    attach_voucher = models.BooleanField(default=False)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Kolejka email"
        verbose_name_plural = "Kolejka email"

    def __str__(self) -> str:
        return f"[{self.status}] {self.recipient_email}: {self.subject}"
