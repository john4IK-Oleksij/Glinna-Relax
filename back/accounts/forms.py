"""Strict forms with explicit field whitelisting (anti-mass-assignment) & 15-min OTP reset."""

from __future__ import annotations

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

from .models import UserProfile

User = get_user_model()


class GuestRegistrationForm(UserCreationForm):
    """Public registration form — always assigns Role.USER, never binds staff/superuser/role."""

    email = forms.EmailField(required=True)
    first_name = forms.CharField(max_length=150, required=True)
    last_name = forms.CharField(max_length=150, required=False)
    phone = forms.CharField(max_length=30, required=False)

    class Meta:
        model = User
        fields = ("username", "email", "first_name", "last_name", "password1", "password2")

    def save(self, commit: bool = True) -> User:
        user = super().save(commit=commit)
        if commit:
            UserProfile.objects.update_or_create(
                user=user,
                defaults={
                    "role": UserProfile.Role.USER,
                    "phone": self.cleaned_data.get("phone", ""),
                },
            )
        return user


class GuestProfileUpdateForm(forms.Form):
    """Whitelisted profile fields editable by the authenticated user."""

    first_name = forms.CharField(max_length=150, required=True)
    last_name = forms.CharField(max_length=150, required=False)
    phone = forms.CharField(max_length=30, required=False)


class OTPRequestForm(forms.Form):
    """Requests a 6-digit 15-minute password reset OTP by email."""

    email = forms.EmailField(required=True)


class OTPVerifyResetForm(forms.Form):
    """Verifies the 6-digit OTP and sets a new password."""

    email = forms.EmailField(required=True)
    code = forms.CharField(max_length=6, min_length=6, required=True)
    new_password1 = forms.CharField(widget=forms.PasswordInput, min_length=8, required=True)
    new_password2 = forms.CharField(widget=forms.PasswordInput, min_length=8, required=True)

    def clean(self) -> dict[str, object]:
        cleaned = super().clean() or {}
        if cleaned.get("new_password1") != cleaned.get("new_password2"):
            self.add_error("new_password2", "Hasła muszą być identyczne.")
        return cleaned
