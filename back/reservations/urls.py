from django.urls import path

from .views import AvailabilityAPIView, BookingPageView, ReservationDetailView

app_name = "reservations"

urlpatterns = [
    path("api/availability/", AvailabilityAPIView.as_view(), name="availability_api"),
    path("rezerwacja/", BookingPageView.as_view(), name="booking"),
    path(
        "account/reservations/<uuid:public_id>/",
        ReservationDetailView.as_view(),
        name="detail",
    ),
]
