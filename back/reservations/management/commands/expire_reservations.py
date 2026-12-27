"""Management command to expire unconfirmed PENDING reservations."""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand

from reservations.services import expire_pending_reservations


class Command(BaseCommand):
    help = "Expires PENDING reservations whose hold window has elapsed."

    def handle(self, *args: Any, **options: Any) -> None:
        count = expire_pending_reservations()
        self.stdout.write(self.style.SUCCESS(f"Expired {count} reservation(s)."))
