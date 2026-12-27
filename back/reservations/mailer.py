"""Transactional EmailOutbox helpers with header-injection protection."""

from __future__ import annotations

from django.conf import settings
from django.core.mail import EmailMessage
from django.utils import timezone

from .models import EmailOutbox, Reservation
from .voucher import build_booking_voucher_pdf


def clean_email_subject(subject: str) -> str:
    """Strips CR/LF characters to prevent email header injection."""
    return " ".join(subject.replace("\r", " ").replace("\n", " ").split())


def enqueue_reservation_email(
    *,
    reservation: Reservation,
    recipient_email: str,
    subject: str,
    body: str,
    attach_voucher: bool = False,
) -> EmailOutbox:
    """Queues an outgoing email in EmailOutbox (safe to call inside transaction.on_commit)."""
    return EmailOutbox.objects.create(
        reservation=reservation,
        recipient_email=recipient_email,
        subject=clean_email_subject(subject),
        body=body,
        attach_voucher=attach_voucher,
    )


def process_pending_emails(limit: int = 50) -> int:
    """Sends pending EmailOutbox entries using configured Django email backend."""
    sent_count = 0
    pending = EmailOutbox.objects.select_related("reservation", "reservation__cabin").filter(
        status=EmailOutbox.Status.PENDING
    )[:limit]

    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "kontakt@glinna-relax.pl")
    for item in pending:
        try:
            msg = EmailMessage(
                subject=clean_email_subject(item.subject),
                body=item.body,
                from_email=from_email,
                to=[item.recipient_email],
            )
            if item.attach_voucher and item.reservation is not None:
                pdf_bytes = build_booking_voucher_pdf(item.reservation)
                msg.attach(
                    filename=f"voucher-{item.reservation.reference_code}.pdf",
                    content=pdf_bytes,
                    mimetype="application/pdf",
                )
            msg.send(fail_silently=False)
            item.status = EmailOutbox.Status.SENT
            item.sent_at = timezone.now()
            item.attempts += 1
            item.last_error = ""
            item.save(update_fields=["status", "sent_at", "attempts", "last_error"])
            sent_count += 1
        except Exception as exc:  # noqa: BLE001
            item.status = EmailOutbox.Status.FAILED
            item.attempts += 1
            item.last_error = str(exc)[:500]
            item.save(update_fields=["status", "attempts", "last_error"])
    return sent_count
