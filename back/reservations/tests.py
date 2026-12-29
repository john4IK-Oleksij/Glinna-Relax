"""Tests for Phase 4 reservations, anti-overbooking, pricing, availability API, and IDOR."""

from __future__ import annotations

import secrets
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from accounts.models import UserProfile
from catalog.models import Addon, Cabin, SeasonPrice
from reservations.models import Reservation
from reservations.services import (
    CabinUnavailableError,
    InvalidReservationError,
    create_reservation,
)

User = get_user_model()


@pytest.mark.django_db
def test_create_reservation_and_prevent_double_booking() -> None:
    cabin = Cabin.objects.create(
        slug="domek-1",
        name="Domek 1",
        short_description="Z balią",
        base_price_per_night=Decimal("400.00"),
        max_guests=4,
        has_private_balia=True,
        map_pin_id="pin-cabin-1",
    )
    SeasonPrice.objects.create(
        cabin=cabin,
        season_name="Lato",
        start_date=date(2026, 7, 1),
        end_date=date(2026, 7, 31),
        price_per_night=Decimal("500.00"),
    )

    res = create_reservation(
        cabin_id=cabin.pk,
        check_in=date(2026, 7, 10),
        check_out=date(2026, 7, 12),
        guests_count=2,
        guest_name="Jan Kowalski",
        guest_email="jan@example.com",
        guest_phone="+48500111222",
    )
    assert res.total_price == Decimal("1000.00")
    assert res.deposit_amount == Decimal("300.00")
    assert res.status == Reservation.Status.PENDING

    # Overlapping dates must raise CabinUnavailableError
    with pytest.raises(CabinUnavailableError):
        create_reservation(
            cabin_id=cabin.pk,
            check_in=date(2026, 7, 11),
            check_out=date(2026, 7, 14),
            guests_count=2,
            guest_name="Anna Nowak",
            guest_email="anna@example.com",
            guest_phone="+48600222333",
        )


@pytest.mark.django_db
def test_cabin_specific_addon_rejected_for_other_cabin() -> None:
    cabin_balia = Cabin.objects.create(
        slug="domek-b",
        name="Domek 1",
        short_description="Z balią",
        base_price_per_night=Decimal("500.00"),
        has_private_balia=True,
    )
    cabin_std = Cabin.objects.create(
        slug="domek-s",
        name="Domek 2",
        short_description="Standard",
        base_price_per_night=Decimal("380.00"),
        has_private_balia=False,
    )
    balia = Addon.objects.create(
        slug="balia",
        name="Podgrzewana balia",
        scope=Addon.Scope.CABIN_SPECIFIC,
        price=Decimal("200.00"),
    )
    balia.allowed_cabins.add(cabin_balia)

    with pytest.raises(InvalidReservationError):
        create_reservation(
            cabin_id=cabin_std.pk,
            check_in=date(2026, 8, 1),
            check_out=date(2026, 8, 3),
            guests_count=2,
            guest_name="Marek",
            guest_email="marek@example.com",
            guest_phone="+48500333444",
            addon_ids=[balia.pk],
        )


@pytest.mark.django_db
def test_availability_api_and_expire_command_and_idor(client: Client) -> None:
    ephemeral_pw = secrets.token_urlsafe(16)
    guest_a = User.objects.create_user(username="guest_a", password=ephemeral_pw)
    guest_b = User.objects.create_user(username="guest_b", password=ephemeral_pw)
    UserProfile.objects.create(user=guest_a, role=UserProfile.Role.USER)
    UserProfile.objects.create(user=guest_b, role=UserProfile.Role.USER)

    cabin = Cabin.objects.create(
        slug="domek-api",
        name="Domek 3",
        short_description="Standard",
        base_price_per_night=Decimal("400.00"),
        map_pin_id="pin-cabin-3",
    )
    res = create_reservation(
        cabin_id=cabin.pk,
        check_in=date(2026, 9, 1),
        check_out=date(2026, 9, 4),
        guests_count=2,
        guest_name="Guest A",
        guest_email="a@example.com",
        guest_phone="+48500000111",
        guest=guest_a,
    )

    # Availability API reports cabin as unavailable for overlapping range
    api_url = reverse("reservations:availability_api")
    resp = client.get(api_url, {"check_in": "2026-09-02", "check_out": "2026-09-03"})
    assert resp.status_code == 200
    assert resp.json()["cabins"][0]["available"] is False

    # IDOR check: Guest B cannot view Guest A's reservation
    detail_url = reverse("reservations:detail", args=[res.public_id])
    client.force_login(guest_b)
    assert client.get(detail_url).status_code == 404
    client.force_login(guest_a)
    assert client.get(detail_url).status_code == 200

    # Expire command frees the dates once expires_at has passed
    Reservation.objects.filter(pk=res.pk).update(expires_at=timezone.now() - timedelta(minutes=5))
    call_command("expire_reservations")
    res.refresh_from_db()
    assert res.status == Reservation.Status.EXPIRED
    resp_after = client.get(api_url, {"check_in": "2026-09-02", "check_out": "2026-09-03"})
    assert resp_after.json()["cabins"][0]["available"] is True


@pytest.mark.django_db(transaction=True)
def test_owner_confirm_queues_pdf_voucher_email_and_voucher_idor(
    client: Client,
    mailoutbox: list,
) -> None:
    from reservations.mailer import clean_email_subject
    from reservations.models import EmailOutbox

    assert clean_email_subject("Hello\r\nBcc: evil@example.com") == "Hello Bcc: evil@example.com"

    ephemeral_pw = secrets.token_urlsafe(16)
    guest = User.objects.create_user(username="voucher_guest", password=ephemeral_pw)
    other = User.objects.create_user(username="voucher_other", password=ephemeral_pw)
    owner = User.objects.create_user(username="voucher_owner", password=ephemeral_pw)
    UserProfile.objects.create(user=guest, role=UserProfile.Role.USER)
    UserProfile.objects.create(user=other, role=UserProfile.Role.USER)
    UserProfile.objects.create(user=owner, role=UserProfile.Role.MANAGER)

    cabin = Cabin.objects.create(
        slug="domek-voucher",
        name="Domek 1 (balia)",
        short_description="Z balią",
        base_price_per_night=Decimal("500.00"),
    )
    res = create_reservation(
        cabin_id=cabin.pk,
        check_in=date(2026, 10, 1),
        check_out=date(2026, 10, 3),
        guests_count=2,
        guest_name="Jan Voucher",
        guest_email="voucher@example.com",
        guest_phone="+48500111222",
        guest=guest,
    )

    confirm_url = reverse("reservations:owner_confirm", args=[res.public_id])
    # Guest cannot confirm (403)
    client.force_login(guest)
    assert client.post(confirm_url).status_code == 403

    # Owner confirms -> EmailOutbox row created -> process_emails sends with PDF attachment
    client.force_login(owner)
    assert client.post(confirm_url).status_code == 302
    assert EmailOutbox.objects.filter(reservation=res, attach_voucher=True).count() == 1

    call_command("process_emails")
    assert len(mailoutbox) == 1
    assert mailoutbox[0].to == ["voucher@example.com"]
    assert len(mailoutbox[0].attachments) == 1
    filename, content, mimetype = mailoutbox[0].attachments[0]
    assert filename.endswith(".pdf")
    assert mimetype == "application/pdf"
    assert content.startswith(b"%PDF-")

    # Voucher download IDOR check
    voucher_url = reverse("reservations:voucher", args=[res.public_id])
    client.force_login(other)
    assert client.get(voucher_url).status_code == 404
    client.force_login(guest)
    pdf_resp = client.get(voucher_url)
    assert pdf_resp.status_code == 200
    assert pdf_resp["Content-Type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")


@pytest.mark.django_db(transaction=True)
def test_stripe_webhook_signature_and_idempotency(
    client: Client,
    settings: object,
) -> None:
    import hashlib
    import hmac
    import json
    import time

    from reservations.models import EmailOutbox

    webhook_secret = f"whsec_{secrets.token_hex(16)}"
    settings.STRIPE_WEBHOOK_SECRET = webhook_secret  # type: ignore[attr-defined]
    webhook_url = reverse("reservations:stripe_webhook")

    def _sign(payload_bytes: bytes) -> str:
        ts = str(int(time.time()))
        signed = f"{ts}.{payload_bytes.decode('utf-8')}".encode()
        sig = hmac.new(webhook_secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()
        return f"t={ts},v1={sig}"

    # Missing or forged signature -> 400
    assert client.post(webhook_url, data=b"{}", content_type="application/json").status_code == 400
    assert (
        client.post(
            webhook_url,
            data=b"{}",
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE="t=1,v1=forged",
        ).status_code
        == 400
    )

    cabin = Cabin.objects.create(
        slug="domek-stripe",
        name="Domek 1 (balia)",
        short_description="Z balią",
        base_price_per_night=Decimal("500.00"),
    )
    res = create_reservation(
        cabin_id=cabin.pk,
        check_in=date(2026, 11, 1),
        check_out=date(2026, 11, 3),
        guests_count=2,
        guest_name="Piotr Stripe",
        guest_email="piotr@example.com",
        guest_phone="+48500999000",
    )

    # Unpaid or wrong-amount webhook must NOT confirm reservation
    unpaid_payload = json.dumps(
        {
            "id": "evt_unpaid",
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "id": "cs_unpaid",
                    "client_reference_id": str(res.public_id),
                    "payment_status": "unpaid",
                    "currency": "pln",
                    "amount_total": int(res.deposit_amount * 100),
                }
            },
        }
    ).encode("utf-8")
    resp_unpaid = client.post(
        webhook_url,
        data=unpaid_payload,
        content_type="application/json",
        HTTP_STRIPE_SIGNATURE=_sign(unpaid_payload),
    )
    assert resp_unpaid.status_code == 200
    res.refresh_from_db()
    assert res.status == Reservation.Status.PENDING
    assert res.payment_status == Reservation.PaymentStatus.UNPAID

    # Real HMAC-SHA256 verified paid webhook confirms reservation & queues 1 PDF voucher email
    paid_payload = json.dumps(
        {
            "id": "evt_paid",
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "id": "cs_paid_12345",
                    "client_reference_id": str(res.public_id),
                    "payment_status": "paid",
                    "currency": "pln",
                    "amount_total": int(res.deposit_amount * 100),
                }
            },
        }
    ).encode("utf-8")
    sig_header = _sign(paid_payload)

    resp1 = client.post(
        webhook_url,
        data=paid_payload,
        content_type="application/json",
        HTTP_STRIPE_SIGNATURE=sig_header,
    )
    assert resp1.status_code == 200
    res.refresh_from_db()
    assert res.status == Reservation.Status.CONFIRMED
    assert res.payment_status == Reservation.PaymentStatus.DEPOSIT_PAID
    assert EmailOutbox.objects.filter(reservation=res, attach_voucher=True).count() == 1

    # Replay / duplicate webhook is idempotent — still only 1 email queued
    resp2 = client.post(
        webhook_url,
        data=paid_payload,
        content_type="application/json",
        HTTP_STRIPE_SIGNATURE=sig_header,
    )
    assert resp2.status_code == 200
    assert EmailOutbox.objects.filter(reservation=res, attach_voucher=True).count() == 1
