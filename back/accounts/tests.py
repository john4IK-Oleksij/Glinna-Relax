"""Security & RBAC tests for Phase 3 (allowed & denied direct HTTP requests)."""

from __future__ import annotations

import secrets

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse

from accounts.models import UserProfile

User = get_user_model()


@pytest.mark.django_db
def test_registration_enforces_guest_role_against_mass_assignment(client: Client) -> None:
    ephemeral_pw = secrets.token_urlsafe(16)
    response = client.post(
        reverse("accounts:register"),
        data={
            "username": "jan_kowalski",
            "email": "jan@example.com",
            "first_name": "Jan",
            "last_name": "Kowalski",
            "phone": "+48500111222",
            "password1": ephemeral_pw,
            "password2": ephemeral_pw,
            "role": UserProfile.Role.OWNER,
            "is_superuser": True,
            "is_staff": True,
        },
    )
    assert response.status_code == 302
    user = User.objects.get(username="jan_kowalski")
    assert user.is_superuser is False
    assert user.is_staff is False
    assert user.profile.role == UserProfile.Role.GUEST


@pytest.mark.django_db
def test_rbac_owner_portal_denied_for_guest_and_allowed_for_owner(client: Client) -> None:
    ephemeral_pw = secrets.token_urlsafe(16)
    guest = User.objects.create_user(username="guest1", password=ephemeral_pw)
    UserProfile.objects.create(user=guest, role=UserProfile.Role.GUEST)

    owner = User.objects.create_user(username="owner1", password=ephemeral_pw)
    UserProfile.objects.create(user=owner, role=UserProfile.Role.OWNER)

    # Anonymous -> redirected to login
    anon_resp = client.get(reverse("accounts:owner_portal"))
    assert anon_resp.status_code == 302

    # Guest -> 403 Forbidden
    client.force_login(guest)
    guest_resp = client.get(reverse("accounts:owner_portal"))
    assert guest_resp.status_code == 403

    # Owner -> 200 OK
    client.force_login(owner)
    owner_resp = client.get(reverse("accounts:owner_portal"))
    assert owner_resp.status_code == 200


@pytest.mark.django_db
def test_logout_is_post_only_and_gdpr_delete_anonymizes(client: Client) -> None:
    guest = User.objects.create_user(
        username="anna_nowak",
        email="anna@example.com",
        first_name="Anna",
        password=secrets.token_urlsafe(16),
    )
    UserProfile.objects.create(user=guest, role=UserProfile.Role.GUEST, phone="+48600999888")
    client.force_login(guest)

    # GET logout must be rejected (405 Method Not Allowed)
    assert client.get(reverse("accounts:logout")).status_code == 405

    # POST GDPR delete anonymizes & deactivates user
    del_resp = client.post(reverse("accounts:gdpr_delete"))
    assert del_resp.status_code == 302
    guest.refresh_from_db()
    assert guest.is_active is False
    assert guest.username.startswith("deleted_")
    assert guest.email.endswith("@anonymized.invalid")
    assert guest.profile.is_anonymized is True
    assert guest.profile.phone == ""
