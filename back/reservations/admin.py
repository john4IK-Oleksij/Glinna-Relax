from typing import Any

from django.contrib import admin
from django.db import transaction
from django.http import HttpRequest
from django.utils.html import format_html

from .mailer import enqueue_reservation_email, process_pending_emails
from .models import EmailOutbox, Reservation
from .services import build_reservation_email_content

_STATUS_COLORS = {
    Reservation.Status.CONFIRMED: "#2ecc71",
    Reservation.Status.PENDING: "#f1c40f",
    Reservation.Status.CANCELLED: "#e74c3c",
    Reservation.Status.BLOCKED_BY_OWNER: "#e74c3c",
    Reservation.Status.COMPLETED: "#f5f5f5",
    Reservation.Status.EXPIRED: "#f5f5f5",
}


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = (
        "reference_code",
        "cabin",
        "guest_name",
        "check_in",
        "check_out",
        "colored_status",
        "payment_status",
        "total_price",
    )
    list_filter = ("status", "payment_status", "cabin", "created_by_owner")
    search_fields = ("reference_code", "guest_name", "guest_email", "guest_phone")
    readonly_fields = ("public_id", "reference_code", "created_at", "updated_at")
    filter_horizontal = ("addons",)

    @admin.display(description="Status", ordering="status")
    def colored_status(self, obj: Reservation) -> str:
        color = _STATUS_COLORS.get(obj.status, "#f5f5f5")
        return format_html(
            '<span style="color: {}; font-weight: 700;">{}</span>',
            color,
            obj.get_status_display(),
        )

    def save_model(
        self,
        request: HttpRequest,
        obj: Reservation,
        form: Any,
        change: bool,
    ) -> None:
        old_status = None
        if change and obj.pk:
            old_status = (
                Reservation.objects.filter(pk=obj.pk)
                .values_list("status", flat=True)
                .first()
            )
        super().save_model(request, obj, form, change)

        if old_status != obj.status:
            if obj.status == Reservation.Status.CONFIRMED:
                def _send_confirm() -> None:
                    subject, body = build_reservation_email_content(obj, "confirmed")
                    enqueue_reservation_email(
                        reservation=obj,
                        recipient_email=obj.guest_email,
                        subject=subject,
                        body=body,
                        attach_voucher=True,
                    )
                    process_pending_emails(limit=5)

                transaction.on_commit(_send_confirm)
            elif obj.status == Reservation.Status.CANCELLED:
                def _send_cancel() -> None:
                    subject, body = build_reservation_email_content(obj, "cancelled")
                    enqueue_reservation_email(
                        reservation=obj,
                        recipient_email=obj.guest_email,
                        subject=subject,
                        body=body,
                        attach_voucher=False,
                    )
                    process_pending_emails(limit=5)

                transaction.on_commit(_send_cancel)


@admin.register(EmailOutbox)
class EmailOutboxAdmin(admin.ModelAdmin):
    list_display = ("recipient_email", "subject", "status", "attach_voucher", "attempts", "sent_at")
    list_filter = ("status", "attach_voucher")
    search_fields = ("recipient_email", "subject")
    readonly_fields = ("created_at", "sent_at")
    actions = ["send_pending_now"]

    @admin.action(description="Wyślij oczekujące emaile teraz (Brevo)")
    def send_pending_now(self, request: HttpRequest, queryset: Any) -> None:
        sent = process_pending_emails(limit=50)
        self.message_user(request, f"Wysłano {sent} email(i) przez Brevo.")
