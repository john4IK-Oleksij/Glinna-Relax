from django.urls import path

from .views import (
    GuestCabinetView,
    GuestGDPRDeleteView,
    GuestLoginView,
    GuestLogoutView,
    GuestRegisterView,
    OwnerPortalView,
    PasswordResetOTPRequestView,
    PasswordResetOTPVerifyView,
    UserPasswordChangeView,
)

app_name = "accounts"

urlpatterns = [
    path("accounts/login/", GuestLoginView.as_view(), name="login"),
    path("accounts/logout/", GuestLogoutView.as_view(), name="logout"),
    path("accounts/register/", GuestRegisterView.as_view(), name="register"),
    path("accounts/password-change/", UserPasswordChangeView.as_view(), name="password_change"),
    path("accounts/password-reset/", PasswordResetOTPRequestView.as_view(), name="otp_request"),
    path(
        "accounts/password-reset/verify/",
        PasswordResetOTPVerifyView.as_view(),
        name="otp_verify",
    ),
    path("account/", GuestCabinetView.as_view(), name="cabinet"),
    path("account/delete/", GuestGDPRDeleteView.as_view(), name="gdpr_delete"),
    path("manager/", OwnerPortalView.as_view(), name="manager_cabinet"),
    path("owner/", OwnerPortalView.as_view(), name="owner_portal"),
]
