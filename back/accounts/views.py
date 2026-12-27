"""Authentication, Guest Cabinet, GDPR Deletion, and Owner Portal views."""

from __future__ import annotations

from typing import Any

from django.contrib.auth import login, logout
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView, LogoutView
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import FormView, TemplateView

from .forms import GuestProfileUpdateForm, GuestRegistrationForm
from .mixins import OwnerRequiredMixin
from .models import UserProfile


class GuestLoginView(LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def get_success_url(self) -> str:
        user = self.request.user
        if user.is_superuser:
            return "/backstage/"
        profile, _ = UserProfile.objects.get_or_create(user=user)
        if profile.role == UserProfile.Role.OWNER:
            return str(reverse_lazy("accounts:owner_portal"))
        return str(reverse_lazy("accounts:cabinet"))


class GuestLogoutView(LogoutView):
    """POST-only logout with CSRF protection."""

    http_method_names = ["post"]
    next_page = reverse_lazy("catalog:home")


class GuestRegisterView(FormView):
    template_name = "accounts/register.html"
    form_class = GuestRegistrationForm
    success_url = reverse_lazy("accounts:cabinet")

    def form_valid(self, form: GuestRegistrationForm) -> HttpResponse:
        user = form.save()
        login(self.request, user)
        return super().form_valid(form)


class GuestCabinetView(LoginRequiredMixin, FormView):
    template_name = "accounts/cabinet.html"
    form_class = GuestProfileUpdateForm
    success_url = reverse_lazy("accounts:cabinet")

    def get_initial(self) -> dict[str, Any]:
        profile, _ = UserProfile.objects.get_or_create(user=self.request.user)
        return {
            "first_name": self.request.user.first_name,
            "last_name": self.request.user.last_name,
            "phone": profile.phone,
        }

    def form_valid(self, form: GuestProfileUpdateForm) -> HttpResponse:
        user = self.request.user
        user.first_name = form.cleaned_data["first_name"]
        user.last_name = form.cleaned_data["last_name"]
        user.save(update_fields=["first_name", "last_name"])
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.phone = form.cleaned_data["phone"]
        profile.save(update_fields=["phone"])
        return super().form_valid(form)


class GuestGDPRDeleteView(LoginRequiredMixin, View):
    """POST-only GDPR anonymization and deactivation."""

    http_method_names = ["post"]

    def post(self, request: HttpRequest) -> HttpResponse:
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        profile.anonymize_and_deactivate()
        logout(request)
        return redirect("catalog:home")


class OwnerPortalView(OwnerRequiredMixin, TemplateView):
    """Dedicated Owner/Manager portal (territory map & bookings added in Phase 4–5)."""

    template_name = "accounts/owner_portal.html"
