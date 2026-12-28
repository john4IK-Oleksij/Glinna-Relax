from django.urls import path

from .views import (
    AvailabilityAPIView,
    BookingPageView,
    OwnerCancelReservationView,
    OwnerConfirmReservationView,
    ReservationDetailView,
    ReservationVoucherView,
    StartDepositCheckoutView,
    StripeWebhookView,
    UserCancelReservationView,
)

app_name = "reservations"

urlpatterns = [
    path("api/availability/", AvailabilityAPIView.as_view(), name="availability_api"),
    path("rezerwacja/", BookingPageView.as_view(), name="booking"),
    path(
        "account/reservations/<uuid:public_id>/",
        ReservationDetailView.as_view(),
        name="detail",
    ),
    path(
        "account/reservations/<uuid:public_id>/cancel/",
        UserCancelReservationView.as_view(),
        name="user_cancel",
    ),
    path(
        "account/reservations/<uuid:public_id>/voucher/",
        ReservationVoucherView.as_view(),
        name="voucher",
    ),
    path(
        "account/reservations/<uuid:public_id>/pay/",
        StartDepositCheckoutView.as_view(),
        name="pay_deposit",
    ),
    path(
        "payments/stripe/webhook/",
        StripeWebhookView.as_view(),
        name="stripe_webhook",
    ),
    path(
        "owner/reservations/<uuid:public_id>/confirm/",
        OwnerConfirmReservationView.as_view(),
        name="owner_confirm",
    ),
    path(
        "owner/reservations/<uuid:public_id>/cancel/",
        OwnerCancelReservationView.as_view(),
        name="owner_cancel",
    ),
]
