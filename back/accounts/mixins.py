"""RBAC access-control mixins for Guest and Owner portals."""

from __future__ import annotations

from typing import Any

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse

from .models import UserProfile


class OwnerRequiredMixin(LoginRequiredMixin):
    """Restricts access strictly to OWNER or SUPERADMIN users."""

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        if not profile.is_owner_or_admin:
            raise PermissionDenied("Dostęp wyłącznie dla właściciela obiektu.")
        return super().dispatch(request, *args, **kwargs)
