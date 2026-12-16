"""Bill-pay provider interface (Phase 7, research R2).

One interface for LUKU (TANESCO prepaid electricity) and DAWASA (water) through an aggregator.
``lookup`` and ``deliver`` are synchronous, as aggregator vend APIs are.

The class is chosen by ``settings.BILL_PAY_BACKEND``:
- ``ConsoleBillPayBackend`` (dev): numbers starting ``0000`` are not found; DAWASA accounts owe
  TSh 23,500; numbers ending ``9999`` fail their first delivery attempt so the staff retry window
  can be tried; deliveries log ``[BillPay deliver ...]``.
- ``LocmemBillPayBackend`` (tests): ``outbox``, ``fail_next``, ``not_found`` and ``outstanding``.
"""
import hashlib
import logging
from dataclasses import dataclass

from django.conf import settings
from django.utils.module_loading import import_string

logger = logging.getLogger("dalali.billpay")


class AccountNotFound(Exception):
    """The provider does not know this meter/account (or it is blocked)."""


class ProviderUnavailable(Exception):
    """The provider could not be reached; nothing was bought."""


class DeliveryRejected(Exception):
    """The provider refused this purchase."""


@dataclass
class Lookup:
    customer_name: str
    outstanding_tsh: int | None = None


@dataclass
class Delivery:
    token: str = ""
    units: str = ""
    receipt: str = ""


class BillPayBackend:
    def lookup(self, kind: str, number: str) -> Lookup:  # pragma: no cover - interface
        raise NotImplementedError

    def deliver(self, purchase) -> Delivery:  # pragma: no cover - interface
        raise NotImplementedError


def _fake_token(purchase) -> str:
    """20 digits derived from the purchase, so a retry gets the same token."""
    digest = hashlib.sha256(f"luku-{purchase.pk}-{purchase.number}".encode()).hexdigest()
    return str(int(digest, 16))[:20].rjust(20, "0")


def _fake_delivery(purchase) -> Delivery:
    if purchase.kind == "luku":
        units = f"{purchase.amount_tsh / 350:.1f}"  # display only (about TSh 350 per kWh)
        return Delivery(token=_fake_token(purchase), units=units, receipt=f"LK-{purchase.pk:06d}")
    return Delivery(receipt=f"DW-{purchase.pk:06d}")


class ConsoleBillPayBackend(BillPayBackend):
    def lookup(self, kind, number):
        if number.startswith("0000"):
            raise AccountNotFound(number)
        if kind == "dawasa":
            return Lookup(customer_name=f"DEMO WATER {number[-4:]}", outstanding_tsh=23_500)
        return Lookup(customer_name=f"DEMO CUSTOMER {number[-4:]}")

    def deliver(self, purchase):
        if purchase.number.endswith("9999") and purchase.delivery_attempts <= 1:
            raise ProviderUnavailable("Simulated provider outage (first attempt for …9999).")
        delivery = _fake_delivery(purchase)
        logger.info(
            "[BillPay deliver %s %s TSh %s purchase=%s token=%s receipt=%s]",
            purchase.kind, purchase.number, f"{purchase.amount_tsh:,}", purchase.pk,
            delivery.token or "-", delivery.receipt,
        )
        return delivery


class LocmemBillPayBackend(BillPayBackend):
    outbox: list = []  # delivered purchases
    lookups: list = []
    fail_next: bool = False
    not_found: set = set()
    outstanding: int = 23_500

    @classmethod
    def reset(cls):
        cls.outbox.clear()
        cls.lookups.clear()
        cls.fail_next = False
        cls.not_found = set()
        cls.outstanding = 23_500

    def lookup(self, kind, number):
        LocmemBillPayBackend.lookups.append((kind, number))
        if number in LocmemBillPayBackend.not_found:
            raise AccountNotFound(number)
        if LocmemBillPayBackend.fail_next:
            LocmemBillPayBackend.fail_next = False
            raise ProviderUnavailable("Simulated provider outage.")
        if kind == "dawasa":
            return Lookup(customer_name="TEST WATER", outstanding_tsh=LocmemBillPayBackend.outstanding)
        return Lookup(customer_name="TEST CUSTOMER")

    def deliver(self, purchase):
        if LocmemBillPayBackend.fail_next:
            LocmemBillPayBackend.fail_next = False
            raise ProviderUnavailable("Simulated provider outage.")
        LocmemBillPayBackend.outbox.append(purchase.pk)
        return _fake_delivery(purchase)


def get_backend() -> BillPayBackend:
    return import_string(settings.BILL_PAY_BACKEND)()
