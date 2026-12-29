"""Tests for Phase 2 dynamic catalog models, constraints, translations, and CBV views."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from django.db import IntegrityError
from django.test import Client
from django.urls import reverse

from catalog.models import Addon, Attraction, Cabin, SeasonPrice


@pytest.mark.django_db
def test_cabin_creation_and_constraints() -> None:
    cabin = Cabin.objects.create(
        slug="domek-1",
        name="Domek 1",
        short_description="Przytulny domek z balią.",
        base_price_per_night=Decimal("450.00"),
        has_private_balia=True,
        map_pin_id="pin-cabin-1",
    )
    assert cabin.public_id is not None
    assert cabin.is_active is True

    with pytest.raises(IntegrityError):
        Cabin.objects.create(
            slug="domek-invalid",
            name="Invalid",
            short_description="Invalid price",
            base_price_per_night=Decimal("0.00"),
        )


@pytest.mark.django_db
def test_addon_scope_availability() -> None:
    cabin_with_balia = Cabin.objects.create(
        slug="domek-balia",
        name="Domek 1",
        short_description="Z balią",
        base_price_per_night=Decimal("520.00"),
        has_private_balia=True,
    )
    cabin_standard = Cabin.objects.create(
        slug="domek-std",
        name="Domek 2",
        short_description="Standard",
        base_price_per_night=Decimal("380.00"),
        has_private_balia=False,
    )

    sauna = Addon.objects.create(
        slug="sauna",
        name="Sauna beczkowa",
        scope=Addon.Scope.TERRITORY_SHARED,
        price=Decimal("150.00"),
    )
    balia = Addon.objects.create(
        slug="balia",
        name="Podgrzewana balia",
        scope=Addon.Scope.CABIN_SPECIFIC,
        price=Decimal("200.00"),
    )
    balia.allowed_cabins.add(cabin_with_balia)

    assert sauna.is_available_for_cabin(cabin_with_balia) is True
    assert sauna.is_available_for_cabin(cabin_standard) is True
    assert balia.is_available_for_cabin(cabin_with_balia) is True
    assert balia.is_available_for_cabin(cabin_standard) is False


@pytest.mark.django_db
def test_season_price_date_constraint() -> None:
    cabin = Cabin.objects.create(
        slug="domek-season",
        name="Domek 3",
        short_description="Standard",
        base_price_per_night=Decimal("400.00"),
    )
    with pytest.raises(IntegrityError):
        SeasonPrice.objects.create(
            cabin=cabin,
            season_name="Invalid Range",
            start_date=date(2026, 7, 10),
            end_date=date(2026, 7, 5),
            price_per_night=Decimal("500.00"),
        )


@pytest.mark.django_db
def test_public_views_and_inactive_404(client: Client) -> None:
    active_cabin = Cabin.objects.create(
        slug="domek-active",
        name="Domek Active",
        short_description="Active",
        base_price_per_night=Decimal("420.00"),
        is_active=True,
    )
    inactive_cabin = Cabin.objects.create(
        slug="domek-hidden",
        name="Domek Hidden",
        short_description="Hidden",
        base_price_per_night=Decimal("420.00"),
        is_active=False,
    )
    attraction = Attraction.objects.create(
        slug="strefa-grill-sauna",
        section_number="03",
        title="Strefa Grill & Sauna",
        short_description="Sauna beczkowa i ognisko.",
    )

    assert client.get(reverse("catalog:home")).status_code == 200
    cabin_url = reverse("catalog:cabin_detail", args=[active_cabin.slug])
    hidden_url = reverse("catalog:cabin_detail", args=[inactive_cabin.slug])
    attraction_url = reverse("catalog:attraction_detail", args=[attraction.slug])
    assert client.get(cabin_url).status_code == 200
    assert client.get(hidden_url).status_code == 404
    assert client.get(attraction_url).status_code == 200


@pytest.mark.django_db
def test_unified_error_middleware_renders_friendly_page_for_405(client: Client) -> None:
    resp = client.get(reverse("accounts:logout"))
    assert resp.status_code == 405
    assert resp.get("X-Glinna-Error-Rendered") == "1"
    assert "Ta akcja nie jest dostępna" in resp.content.decode("utf-8")


@pytest.mark.django_db
def test_i18n_multilingual_routes_and_switcher(client: Client) -> None:
    resp_pl = client.get("/")
    assert resp_pl.status_code == 200
    html_pl = resp_pl.content.decode("utf-8")
    assert "Zarezerwuj pobyt" in html_pl
    assert "hl=pl" in html_pl

    resp_de = client.get("/de/")
    assert resp_de.status_code == 200
    html_de = resp_de.content.decode("utf-8")
    assert "Aufenthalt buchen" in html_de
    assert "hl=de" in html_de

    resp_uk = client.get("/uk/")
    assert resp_uk.status_code == 200
    html_uk = resp_uk.content.decode("utf-8")
    assert "Забронювати відпочинок" in html_uk
    assert "hl=uk" in html_uk

    resp_switch = client.post("/i18n/setlang/", {"language": "de"}, HTTP_REFERER="http://testserver/")
    assert resp_switch.status_code == 302
    assert resp_switch.headers["Location"] == "http://testserver/de/"

    resp_uk_to_pl = client.post("/uk/i18n/setlang/", {"language": "pl"}, HTTP_REFERER="http://testserver/uk/")
    assert resp_uk_to_pl.status_code == 302
    assert resp_uk_to_pl.headers["Location"] == "http://testserver/"

    resp_uk_to_de = client.post("/uk/i18n/setlang/", {"language": "de"}, HTTP_REFERER="http://testserver/uk/")
    assert resp_uk_to_de.status_code == 302
    assert resp_uk_to_de.headers["Location"] == "http://testserver/de/"

