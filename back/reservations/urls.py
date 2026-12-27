from django.urls import path

from .views import (
    AvailabilityAPIView,
    BookingPageView,
    OwnerCancelReservationView,
    OwnerConfirmReservationView,
    ReservationDetailView,
    ReservationVoucherView,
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
        "account/reservations/<uuid:public_id>/voucher/",
        ReservationVoucherView.as_view(),
        name="voucher",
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
