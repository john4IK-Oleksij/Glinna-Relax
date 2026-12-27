"""Management command to send pending EmailOutbox messages."""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand

from reservations.mailer import process_pending_emails


class Command(BaseCommand):
    help = "Processes pending EmailOutbox items and sends transactional emails."

    def handle(self, *args: Any, **options: Any) -> None:
        sent = process_pending_emails()
        self.stdout.write(self.style.SUCCESS(f"Sent {sent} email(s)."))
