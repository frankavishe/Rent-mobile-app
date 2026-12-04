from django.core.management.base import BaseCommand

from viewings.services import send_due_reminders


class Command(BaseCommand):
    help = "Send one reminder SMS per confirmed viewing that starts within the reminder lead time."

    def handle(self, *args, **options):
        sent = send_due_reminders()
        self.stdout.write(f"Sent {sent} viewing reminder(s).")
