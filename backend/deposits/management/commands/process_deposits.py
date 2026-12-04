from django.core.management.base import BaseCommand

from viewings.services import expire_holds


class Command(BaseCommand):
    help = "Expire viewing holds whose deposit was not paid in time (run every minute)."

    def handle(self, *args, **options):
        count = expire_holds()
        self.stdout.write(f"Expired {count} hold(s).")
