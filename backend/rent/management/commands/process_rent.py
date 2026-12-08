from datetime import date

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from rent import services


class Command(BaseCommand):
    help = "Extend rent schedules, send due rent reminders and overdue notices (run every 60 s)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--today", help="Run as of 09:00 Dar es Salaam time on this date (YYYY-MM-DD; DEBUG only)."
        )

    def handle(self, *args, **options):
        now = None
        if options.get("today"):
            if not settings.DEBUG:
                raise CommandError("--today is only allowed when DEBUG is on.")
            try:
                now = services.at_local(date.fromisoformat(options["today"]))
            except ValueError as exc:
                raise CommandError("Use --today YYYY-MM-DD.") from exc
        counts = services.process(now)
        self.stdout.write(
            f"process_rent: {counts['months_added']} months added, {counts['reminders']} reminders, "
            f"{counts['landlord_notices']} landlord notices"
        )
