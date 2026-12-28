"""Transactional EmailOutbox helpers with Brevo HTTPS API + Django fallback."""

from __future__ import annotations

import base64

import requests
from django.conf import settings
from django.core.mail import EmailMessage
from django.utils import timezone

from .models import EmailOutbox, Reservation
from .voucher import build_booking_voucher_pdf

BREVO_ENDPOINT = "https://api.brevo.com/v3/smtp/email"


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


def _send_via_brevo(
    *,
    api_key: str,
    from_email: str,
    to_email: str,
    subject: str,
    body: str,
    pdf_filename: str | None = None,
    pdf_bytes: bytes | None = None,
) -> None:
    payload: dict[str, object] = {
        "sender": {"name": "Glinna przy Puszczy Bukowej", "email": from_email},
        "to": [{"email": to_email}],
        "subject": subject,
        "textContent": body,
    }
    if pdf_filename and pdf_bytes:
        payload["attachment"] = [
            {"name": pdf_filename, "content": base64.b64encode(pdf_bytes).decode("ascii")}
        ]
    resp = requests.post(
        BREVO_ENDPOINT,
        headers={"api-key": api_key, "Content-Type": "application/json"},
        json=payload,
        timeout=15,
    )
    resp.raise_for_status()


def process_pending_emails(limit: int = 50) -> int:
    """Sends pending EmailOutbox entries via Brevo HTTPS API (prod) or Django backend (dev/test)."""
    sent_count = 0
    pending = EmailOutbox.objects.select_related("reservation", "reservation__cabin").filter(
        status=EmailOutbox.Status.PENDING
    )[:limit]

    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "kontakt@glinna-relax.pl")
    brevo_key = getattr(settings, "BREVO_API_KEY", "")

    for item in pending:
        try:
            subject = clean_email_subject(item.subject)
            pdf_filename: str | None = None
            pdf_bytes: bytes | None = None
            if item.attach_voucher and item.reservation is not None:
                pdf_filename = f"voucher-{item.reservation.reference_code}.pdf"
                pdf_bytes = build_booking_voucher_pdf(item.reservation)

            if brevo_key:
                _send_via_brevo(
                    api_key=brevo_key,
                    from_email=from_email,
                    to_email=item.recipient_email,
                    subject=subject,
                    body=item.body,
                    pdf_filename=pdf_filename,
                    pdf_bytes=pdf_bytes,
                )
            else:
                msg = EmailMessage(
                    subject=subject,
                    body=item.body,
                    from_email=from_email,
                    to=[item.recipient_email],
                )
                if pdf_filename and pdf_bytes:
                    msg.attach(filename=pdf_filename, content=pdf_bytes, mimetype="application/pdf")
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
