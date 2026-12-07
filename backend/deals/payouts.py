"""Landlord payouts: the split disbursement (Phase 5, research R4).

A backend only *sends* a transfer to the destination copied onto the attempt and returns the
provider reference (or None); the outcome arrives later through the shared payment callback.
The class is chosen by ``settings.PAYOUT_BACKEND``.
"""
import logging

from django.conf import settings
from django.utils.module_loading import import_string

from deposits.gateway import GatewayUnavailable

logger = logging.getLogger("dalali.payouts")


class PayoutBackend:
    def send(self, attempt):  # pragma: no cover - interface
        raise NotImplementedError


class ConsolePayoutBackend(PayoutBackend):
    def send(self, attempt):
        if attempt.destination_kind == "wallet":
            where = f"{attempt.destination_provider} {attempt.destination_phone}"
        else:
            where = f"bank {attempt.destination_bank} …{attempt.destination_account_number[-4:]}"
        logger.info(
            "[Payout TSh %s to %s request=%s]", f"{attempt.amount_tsh:,}", where, attempt.request_id
        )
        return None


class LocmemPayoutBackend(PayoutBackend):
    outbox: list = []
    fail_next: bool = False

    @classmethod
    def reset(cls):
        cls.outbox.clear()
        cls.fail_next = False

    def send(self, attempt):
        if LocmemPayoutBackend.fail_next:
            LocmemPayoutBackend.fail_next = False
            raise GatewayUnavailable("Simulated payout outage.")
        LocmemPayoutBackend.outbox.append(attempt)
        return f"LOC-PAY-{attempt.pk}"


def get_backend() -> PayoutBackend:
    return import_string(settings.PAYOUT_BACKEND)()


def is_console() -> bool:
    return isinstance(get_backend(), ConsolePayoutBackend)
