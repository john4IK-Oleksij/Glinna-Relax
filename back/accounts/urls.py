from django.urls import path

from .views import (
    GuestCabinetView,
    GuestGDPRDeleteView,
    GuestLoginView,
    GuestLogoutView,
    GuestRegisterView,
    OwnerPortalView,
)

app_name = "accounts"

urlpatterns = [
    path("accounts/login/", GuestLoginView.as_view(), name="login"),
    path("accounts/logout/", GuestLogoutView.as_view(), name="logout"),
    path("accounts/register/", GuestRegisterView.as_view(), name="register"),
    path("account/", GuestCabinetView.as_view(), name="cabinet"),
    path("account/delete/", GuestGDPRDeleteView.as_view(), name="gdpr_delete"),
    path("owner/", OwnerPortalView.as_view(), name="owner_portal"),
]
