from django.core.management.base import BaseCommand, CommandError

from deposits import gateway, services


def _console_active() -> bool:
    from deals import bank, payouts

    return gateway.is_console() or bank.is_console() or payouts.is_console()


class Command(BaseCommand):
    help = (
        "Dev only: settle a pending mobile-money, bank-transfer or payout request (deposit, deal or "
        "rent) as the provider would. The request id is in the [MobileMoney ...], [BankTransfer ...] "
        "or [Payout ...] log line."
    )

    def add_arguments(self, parser):
        parser.add_argument("request_id")
        parser.add_argument("outcome", choices=["approve", "decline"])
        parser.add_argument("--amount", type=int, default=None, help="Amount the provider reports.")
        parser.add_argument("--force", action="store_true", help="Run even without a console backend.")

    def handle(self, *args, request_id, outcome, amount, force, **options):
        if not (force or _console_active()):
            raise CommandError("simulate_payment only runs with the console payment backends.")
        from deals import services as deal_services
        from deals.models import DealPayment, PayoutAttempt
        from deposits.models import PaymentAttempt
        from rent import services as rent_services
        from rent.models import RentPayment, RentPayoutAttempt

        ok = outcome == "approve"
        try:
            attempt = PaymentAttempt.objects.filter(request_id=request_id).first()
            deal_payment = None if attempt else DealPayment.objects.filter(request_id=request_id).first()
            payout = None if attempt or deal_payment else PayoutAttempt.objects.filter(request_id=request_id).first()
            found = attempt or deal_payment or payout
            rent_payment = None if found else RentPayment.objects.filter(request_id=request_id).first()
            rent_payout = (
                None if found or rent_payment
                else RentPayoutAttempt.objects.filter(request_id=request_id).first()
            )
        except Exception as exc:  # malformed UUID
            raise CommandError(f"No payment request {request_id}.") from exc

        target = attempt or deal_payment or payout or rent_payment or rent_payout
        if target is None:
            raise CommandError(f"No payment request {request_id}.")
        reported = (target.amount_tsh if amount is None else amount) if ok else None
        kwargs = dict(
            provider_ref=f"SIM-{target.pk}", amount_tsh=reported,
            error="" if ok else "Declined (simulated)",
        )
        if attempt is not None:
            result = services.apply_result(attempt.request_id, ok, **kwargs)
            attempt.refresh_from_db()
            self.stdout.write(
                f"{attempt.get_direction_display()} {attempt.request_id}: {result}, "
                f"deposit #{attempt.deposit_id} is now {attempt.deposit.status}."
            )
            return
        if rent_payment is not None or rent_payout is not None:
            result = rent_services.apply_result(target.request_id, ok, **kwargs)
            target.refresh_from_db()
            month = target.month if rent_payment is not None else target.payout.month
            month.refresh_from_db()
            self.stdout.write(
                f"{target} {target.request_id}: {result}, rent month due {month.due_date:%d/%m/%Y} "
                f"is now {month.status}."
            )
            return
        result = deal_services.apply_result(target.request_id, ok, **kwargs)
        target.refresh_from_db()
        deal = target.deal if deal_payment is not None else target.payout.deal
        deal.refresh_from_db()
        self.stdout.write(
            f"{target} {target.request_id}: {result}, deal {deal.reference} is now {deal.status} "
            f"(payout {deal.payout_status})."
        )
