"""User profile, RBAC roles, and GDPR anonymization for Glinna."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models, transaction


class UserProfile(models.Model):
    """Extends Django User with RBAC role and contact details."""

    class Role(models.TextChoices):
        GUEST = "guest", "Gość"
        OWNER = "owner", "Właściciel / Manager"
        SUPERADMIN = "superadmin", "Superadmin"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.GUEST)
    phone = models.CharField(max_length=30, blank=True)
    is_anonymized = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Profil użytkownika"
        verbose_name_plural = "Profile użytkowników"

    @property
    def is_owner_or_admin(self) -> bool:
        return self.user.is_superuser or self.role in {self.Role.OWNER, self.Role.SUPERADMIN}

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

    def save(self, *args: object, **kwargs: object) -> None:
        if self.user.is_superuser and self.role == self.Role.GUEST:
            self.role = self.Role.SUPERADMIN
        super().save(*args, **kwargs)  # type: ignore[arg-type]

    def __str__(self) -> str:
        return f"{self.user.username} ({self.role})"
