"""Strict forms with explicit field whitelisting (anti-mass-assignment)."""

from __future__ import annotations

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

from .models import UserProfile

User = get_user_model()


class GuestRegistrationForm(UserCreationForm):
    """Public guest registration form — never binds role, is_staff, or is_superuser."""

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
                    "role": UserProfile.Role.GUEST,
                    "phone": self.cleaned_data.get("phone", ""),
                },
            )
        return user


class GuestProfileUpdateForm(forms.Form):
    """Whitelisted profile fields editable by the authenticated guest."""

    first_name = forms.CharField(max_length=150, required=True)
    last_name = forms.CharField(max_length=150, required=False)
    phone = forms.CharField(max_length=30, required=False)
