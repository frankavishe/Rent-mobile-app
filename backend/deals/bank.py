"""Bank-transfer collection (Phase 5, research R2).

The tenant pushes the money from their own bank app to the platform account with a unique
reference; the bank's notice arrives later through the shared payment callback. The class is
chosen by ``settings.BANK_TRANSFER_BACKEND``: ``ConsoleBankTransferBackend`` logs the expected
transfer (settle it with ``simulate_payment``), ``LocmemBankTransferBackend`` records it.
"""
import logging

from django.conf import settings
from django.utils.module_loading import import_string

logger = logging.getLogger("dalali.bank")


def make_reference(payment) -> str:
    return f"DD-{payment.deal_id}-{payment.request_id.hex[:4].upper()}"


class BankTransferBackend:
    def instructions(self, payment) -> dict:
        return {
            "bank_name": settings.PLATFORM_BANK_NAME,
            "account_name": settings.PLATFORM_BANK_ACCOUNT_NAME,
            "account_number": settings.PLATFORM_BANK_ACCOUNT_NUMBER,
            "reference": payment.bank_reference or make_reference(payment),
        }


class ConsoleBankTransferBackend(BankTransferBackend):
    def instructions(self, payment):
        info = super().instructions(payment)
        logger.info(
            "[BankTransfer expect TSh %s ref=%s request=%s]",
            f"{payment.amount_tsh:,}", info["reference"], payment.request_id,
        )
        return info


class LocmemBankTransferBackend(BankTransferBackend):
    outbox: list = []

    @classmethod
    def reset(cls):
        cls.outbox.clear()

    def instructions(self, payment):
        info = super().instructions(payment)
        LocmemBankTransferBackend.outbox.append(payment)
        return info


def get_backend() -> BankTransferBackend:
    return import_string(settings.BANK_TRANSFER_BACKEND)()


def is_console() -> bool:
    return isinstance(get_backend(), ConsoleBankTransferBackend)
