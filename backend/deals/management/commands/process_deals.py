from django.core.management.base import BaseCommand

from deals import services


class Command(BaseCommand):
    help = "Expire unpaid deal offers and cancel paid deals the landlord didn't sign in time."

    def handle(self, *args, **options):
        expired, cancelled = services.process_deadlines()
        self.stdout.write(f"Expired {expired} offer(s); cancelled {cancelled} unsigned deal(s).")
