"""Mobile-money gateway (Phase 4, research R1).

One interface for M-Pesa, Airtel Money and Mixx by Yas. A backend only *sends* a request and
returns the provider's reference (or None); the outcome always arrives later through
``deposits.services.apply_result`` (a signed callback, ``simulate_payment``, or a test).

The class is chosen by ``settings.MOBILE_MONEY_BACKEND``:
- ``ConsoleMobileMoneyBackend`` (dev): logs the request and leaves it pending.
- ``LocmemMobileMoneyBackend`` (tests): records requests in ``outbox``; ``fail_next`` simulates
  the provider being down once.
"""
import logging

from django.conf import settings
from django.utils.module_loading import import_string

logger = logging.getLogger("dalali.mobilemoney")


class GatewayUnavailable(Exception):
    """The provider could not be reached; nothing was requested."""


class GatewayRejected(Exception):
    """The provider refused the request outright (e.g. an unknown wallet)."""


class MobileMoneyBackend:
    def collect(self, attempt):
        """Ask the provider to charge ``attempt.phone``. Returns the provider reference or None."""
        raise NotImplementedError

    def refund(self, attempt):
        """Ask the provider to pay ``attempt.amount_tsh`` back to ``attempt.phone``."""
        raise NotImplementedError


class ConsoleMobileMoneyBackend(MobileMoneyBackend):
    def collect(self, attempt):
        logger.info(
            "[MobileMoney collect TSh %s from %s via %s request=%s]",
            f"{attempt.amount_tsh:,}", attempt.phone, attempt.provider, attempt.request_id,
        )
        return None

    def refund(self, attempt):
        logger.info(
            "[MobileMoney refund TSh %s to %s via %s request=%s]",
            f"{attempt.amount_tsh:,}", attempt.phone, attempt.provider, attempt.request_id,
        )
        return None


class LocmemMobileMoneyBackend(MobileMoneyBackend):
    outbox: list = []  # [(direction, attempt), ...]
    fail_next: bool = False

    @classmethod
    def reset(cls):
        cls.outbox.clear()
        cls.fail_next = False

    def _send(self, direction, attempt):
        if LocmemMobileMoneyBackend.fail_next:
            LocmemMobileMoneyBackend.fail_next = False
            raise GatewayUnavailable("Simulated provider outage.")
        LocmemMobileMoneyBackend.outbox.append((direction, attempt))
        return f"LOC-{direction[:3].upper()}-{attempt.pk}"

    def collect(self, attempt):
        return self._send("collect", attempt)

    def refund(self, attempt):
        return self._send("refund", attempt)


def get_backend() -> MobileMoneyBackend:
    return import_string(settings.MOBILE_MONEY_BACKEND)()


def is_console() -> bool:
    """True while the dev console backend is active (enables the simulate tools)."""
    return isinstance(get_backend(), ConsoleMobileMoneyBackend)
