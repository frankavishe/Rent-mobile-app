"""Which providers run on their console (dev) backends, for the simulate tools (research R8)."""

from django.conf import settings

from deals import bank, payouts
from deposits import gateway

from .errors import StaffApiError

CONSOLE_LENDER = "financing.lender.ConsoleLenderBackend"
CONSOLE_BILL_PAY = "bills.provider.ConsoleBillPayBackend"


def console_flags() -> dict:
    return {
        "mobile_money": gateway.is_console(),
        "bank": bank.is_console(),
        "payouts": payouts.is_console(),
        "lender": settings.LENDER_BACKEND == CONSOLE_LENDER,
        "bill_pay": settings.BILL_PAY_BACKEND == CONSOLE_BILL_PAY,
    }


def require_console(flag: str) -> None:
    if not console_flags().get(flag):
        raise StaffApiError(
            "Simulation is only available with the development backends.",
            "simulate_unavailable", 403,
        )
