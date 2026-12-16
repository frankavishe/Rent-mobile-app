from datetime import datetime

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone


class Command(BaseCommand):
    help = (
        "Add-on services housekeeping (Phase 7, research R11): refund failed bill deliveries whose "
        "retry window has passed, expire unpaid moving quotes and close stale financing applications. "
        "Idempotent; the scheduler runs it every 60 seconds."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--now", default=None,
            help="Pretend it is this ISO datetime (Dar es Salaam time if naive). DEBUG only.",
        )

    def handle(self, *args, now=None, **options):
        if now is not None:
            if not settings.DEBUG:
                raise CommandError("--now is only allowed when DEBUG is on.")
            try:
                parsed = datetime.fromisoformat(now)
            except ValueError as exc:
                raise CommandError(f"Not an ISO datetime: {now}") from exc
            now = parsed if timezone.is_aware(parsed) else timezone.make_aware(parsed)
        # Function-level imports keep bills free of module-level imports of moving/financing.
        from bills import services as bills
        from financing import services as financing
        from moving import services as moving

        counts = {
            "bills": bills.process(now),
            "moving": moving.process(now),
            "financing": financing.process(now),
        }
        self.stdout.write(", ".join(f"{k}: {v}" for k, v in counts.items()))
