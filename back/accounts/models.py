"""User profile, 3-role RBAC (USER / MANAGER / ADMIN), GDPR, and 15-min OTP reset."""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models, transaction
from django.utils import timezone


class UserProfile(models.Model):
    """Extends Django User with RBAC role and contact details."""

    class Role(models.TextChoices):
        USER = "user", "Użytkownik"
        MANAGER = "manager", "Manager"
        ADMIN = "admin", "Admin"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.USER)
    phone = models.CharField(max_length=30, blank=True)
    is_anonymized = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Profil użytkownika"
        verbose_name_plural = "Profile użytkowników"

    @property
    def is_manager_or_admin(self) -> bool:
        return self.user.is_superuser or self.role in {self.Role.MANAGER, self.Role.ADMIN}

    @property
    def is_owner_or_admin(self) -> bool:
        """Backwards-compatible alias for Manager/Admin permission checks."""
        return self.is_manager_or_admin

    @property
    def display_label(self) -> str:
        name = self.user.first_name.strip() or self.user.username
        if self.user.is_superuser or self.role == self.Role.ADMIN:
            return "Backstage"
        if self.role == self.Role.MANAGER:
            return f"Manager {name}"
        return name

    def save(self, *args: object, **kwargs: object) -> None:
        if self.user.is_superuser and self.role == self.Role.USER:
            self.role = self.Role.ADMIN
        super().save(*args, **kwargs)  # type: ignore[arg-type]

    @transaction.atomic
    def anonymize_and_deactivate(self) -> None:
        """GDPR-compliant account deletion preserving financial/booking history."""
        token = uuid.uuid4().hex[:12]
        user = self.user
        user.username = f"deleted_{token}"
        user.email = f"deleted_{token}@anonymized.invalid"
        user.first_name = ""
        user.last_name = ""
        user.is_active = False
        user.set_unusable_password()
        user.save(
            update_fields=[
                "username",
                "email",
                "first_name",
                "last_name",
                "is_active",
                "password",
            ]
        )
        self.phone = ""
        self.is_anonymized = True
        self.save(update_fields=["phone", "is_anonymized"])

    def __str__(self) -> str:
        return f"{self.user.username} ({self.role})"


class PasswordResetOTP(models.Model):
    """Single-use 6-digit password reset OTP valid for 15 minutes (stored hashed)."""

    MAX_ATTEMPTS = 5

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="password_reset_otps",
    )
    code_hash = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    failed_attempts = models.PositiveSmallIntegerField(default=0)
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    @staticmethod
    def hash_code(raw_code: str) -> str:
        return hashlib.sha256(raw_code.encode("utf-8")).hexdigest()

    @classmethod
    def issue_for_user(cls, user: object) -> tuple[PasswordResetOTP, str]:
        """Invalidates older unused OTPs and creates a fresh 15-min 6-digit OTP."""
        cls.objects.filter(user=user, is_used=False).update(is_used=True)
        raw_code = f"{secrets.randbelow(1000000):06d}"
        otp = cls.objects.create(
            user=user,
            code_hash=cls.hash_code(raw_code),
            expires_at=timezone.now() + timedelta(minutes=15),
        )
        return otp, raw_code

    def record_failed_attempt(self) -> None:
        """Atomically increments failed_attempts and invalidates OTP at MAX_ATTEMPTS."""
        PasswordResetOTP.objects.filter(pk=self.pk).update(
            failed_attempts=models.F("failed_attempts") + 1
        )
        self.refresh_from_db(fields=["failed_attempts", "is_used"])
        if self.failed_attempts >= self.MAX_ATTEMPTS and not self.is_used:
            self.is_used = True
            self.save(update_fields=["is_used"])

    def is_valid(self, raw_code: str) -> bool:
        if (
            self.is_used
            or self.failed_attempts >= self.MAX_ATTEMPTS
            or timezone.now() > self.expires_at
        ):
            return False
        return secrets.compare_digest(self.code_hash, self.hash_code(raw_code.strip()))
