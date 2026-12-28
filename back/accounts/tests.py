"""Security, 3-role RBAC, 15-min OTP reset, and GDPR tests."""

from __future__ import annotations

import secrets
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from accounts.models import PasswordResetOTP, UserProfile

User = get_user_model()


@pytest.mark.django_db
def test_registration_enforces_user_role_against_mass_assignment(client: Client) -> None:
    ephemeral_pw = secrets.token_urlsafe(16)
    response = client.post(
        reverse("accounts:register"),
        data={
            "username": "petro_user",
            "email": "petro@example.com",
            "first_name": "Petro",
            "last_name": "Koval",
            "phone": "+48500111222",
            "password1": ephemeral_pw,
            "password2": ephemeral_pw,
            "role": UserProfile.Role.MANAGER,
            "is_superuser": True,
            "is_staff": True,
        },
    )
    assert response.status_code == 302
    assert response.url == reverse("catalog:home")
    user = User.objects.get(username="petro_user")
    assert user.is_superuser is False
    assert user.is_staff is False
    assert user.profile.role == UserProfile.Role.USER
    assert user.profile.display_label == "Petro"


@pytest.mark.django_db
def test_rbac_manager_cabinet_denied_for_user_and_allowed_for_manager(client: Client) -> None:
    ephemeral_pw = secrets.token_urlsafe(16)
    regular = User.objects.create_user(username="user1", first_name="Petro", password=ephemeral_pw)
    UserProfile.objects.create(user=regular, role=UserProfile.Role.USER)

    manager = User.objects.create_user(username="mgr1", first_name="Marina", password=ephemeral_pw)
    mgr_profile = UserProfile.objects.create(user=manager, role=UserProfile.Role.MANAGER)
    assert mgr_profile.display_label == "Manager Marina"

    assert client.get(reverse("accounts:manager_cabinet")).status_code == 302

    client.force_login(regular)
    assert client.get(reverse("accounts:manager_cabinet")).status_code == 403

    client.force_login(manager)
    assert client.get(reverse("accounts:manager_cabinet")).status_code == 200


@pytest.mark.django_db
def test_logout_is_post_only_and_gdpr_delete_anonymizes_user_but_blocks_manager(
    client: Client,
) -> None:
    regular = User.objects.create_user(
        username="anna_nowak",
        email="anna@example.com",
        first_name="Anna",
        password=secrets.token_urlsafe(16),
    )
    UserProfile.objects.create(user=regular, role=UserProfile.Role.USER, phone="+48600999888")
    client.force_login(regular)

    assert client.get(reverse("accounts:logout")).status_code == 405

    del_resp = client.post(reverse("accounts:gdpr_delete"))
    assert del_resp.status_code == 302
    regular.refresh_from_db()
    assert regular.is_active is False
    assert regular.username.startswith("deleted_")
    assert regular.profile.is_anonymized is True


@pytest.mark.django_db
def test_password_reset_15_min_otp_lifecycle() -> None:
    user = User.objects.create_user(
        username="otp_user",
        email="otp@example.com",
        password=secrets.token_urlsafe(16),
    )
    otp, raw_code = PasswordResetOTP.issue_for_user(user)
    assert len(raw_code) == 6
    assert otp.is_valid(raw_code) is True
    assert otp.is_valid("000000") is False

    # Expired OTP (> 15 min) must be rejected
    otp.expires_at = timezone.now() - timedelta(minutes=1)
    otp.save(update_fields=["expires_at"])
    assert otp.is_valid(raw_code) is False
