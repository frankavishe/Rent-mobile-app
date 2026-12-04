from django.core.management.base import BaseCommand, CommandError

from deposits import gateway, services


class Command(BaseCommand):
    help = (
        "Dev only: settle a pending mobile-money request as the provider would. "
        "The request id is in the [MobileMoney ...] log line."
    )

    def add_arguments(self, parser):
        parser.add_argument("request_id")
        parser.add_argument("outcome", choices=["approve", "decline"])
        parser.add_argument("--amount", type=int, default=None, help="Amount the provider reports.")
        parser.add_argument("--force", action="store_true", help="Run even without the console backend.")

    def handle(self, *args, request_id, outcome, amount, force, **options):
        if not (force or gateway.is_console()):
            raise CommandError("simulate_payment only runs with the console mobile-money backend.")
        from deposits.models import PaymentAttempt

        attempt = PaymentAttempt.objects.filter(request_id=request_id).first()
        if attempt is None:
            raise CommandError(f"No payment request {request_id}.")
        ok = outcome == "approve"
        result = services.apply_result(
            attempt.request_id, ok, provider_ref=f"SIM-{attempt.pk}",
            amount_tsh=(attempt.amount_tsh if amount is None else amount) if ok else None,
            error="" if ok else "Declined (simulated)",
        )
        attempt.refresh_from_db()
        self.stdout.write(
            f"{attempt.get_direction_display()} {attempt.request_id}: {result}, "
            f"deposit #{attempt.deposit_id} is now {attempt.deposit.status}."
        )
