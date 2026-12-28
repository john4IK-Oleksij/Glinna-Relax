from typing import Any

from django.contrib import admin
from django.db import transaction
from django.http import HttpRequest

from .mailer import enqueue_reservation_email, process_pending_emails
from .models import EmailOutbox, Reservation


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
                    enqueue_reservation_email(
                        reservation=obj,
                        recipient_email=obj.guest_email,
                        subject=f"Potwierdzenie rezerwacji {obj.reference_code} — Glinna",
                        body=(
                            f"Dzień dobry {obj.guest_name},\n\n"
                            f"Twoja rezerwacja domku {obj.cabin.name} "
                            f"({obj.check_in} -> {obj.check_out}) została potwierdzona. "
                            f"W załączniku przesyłamy potwierdzony voucher PDF.\n\n"
                            f"Do zobaczenia w Glinnej przy Puszczy Bukowej!"
                        ),
                        attach_voucher=True,
                    )
                    process_pending_emails(limit=5)

                transaction.on_commit(_send_confirm)
            elif obj.status == Reservation.Status.CANCELLED:
                def _send_cancel() -> None:
                    enqueue_reservation_email(
                        reservation=obj,
                        recipient_email=obj.guest_email,
                        subject=f"Anulowanie rezerwacji {obj.reference_code} — Glinna",
                        body=(
                            f"Dzień dobry {obj.guest_name},\n\n"
                            f"Twoja rezerwacja {obj.reference_code} została anulowana."
                        ),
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
