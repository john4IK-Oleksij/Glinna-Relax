from django.contrib import admin

from .models import Reservation


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = (
        "reference_code",
        "cabin",
        "guest_name",
        "check_in",
        "check_out",
        "status",
        "payment_status",
        "total_price",
    )
    list_filter = ("status", "payment_status", "cabin", "created_by_owner")
    search_fields = ("reference_code", "guest_name", "guest_email", "guest_phone")
    readonly_fields = ("public_id", "reference_code", "created_at", "updated_at")
    filter_horizontal = ("addons",)
