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
    UserProfile.objects.create(user=guest_a, role=UserProfile.Role.GUEST)
    UserProfile.objects.create(user=guest_b, role=UserProfile.Role.GUEST)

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
