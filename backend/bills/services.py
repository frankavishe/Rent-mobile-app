"""LUKU/DAWASA bill pay (Phase 7, US1/US2). Every purchase and payment status change goes through
here; views, admin actions, the payment callback and process_addons never set statuses directly.

Flow (research R3): look up the meter/account -> create the purchase and collect amount + fee by
mobile money -> the callback confirms the exact total -> deliver (synchronously, on commit) ->
token/receipt by SMS. A failed delivery waits ``delivery_retry_minutes`` for a staff retry, then
``process`` refunds the full amount paid. A purchase is never both delivered and refunded: both
paths hold the purchase row lock and check its status.

Lock order: purchase -> payment.
"""
import logging
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts.phone import InvalidPhone as _BadPhone
from accounts.phone import normalize_tz_phone
from deposits import gateway
from viewings.messages import lang_or_default
from viewings.models import NotificationLog

from . import messages, provider
from .models import BillPayment, BillPurchase, BillSettings, Kind, SavedAccount, number_is_valid

logger = logging.getLogger("dalali.bills")

S = BillPurchase.Status
D = BillPayment.Direction
PS = BillPayment.Status
K = NotificationLog.Kind
WALLET_CODES = ("mpesa", "airtel", "mixx")

# A pending wallet collect can be replaced after this long (the tenant ignored the PIN prompt).
REPLACEABLE_AFTER = timedelta(minutes=5)


# --- Errors (codes match contracts/api.md) ----------------------------------------------------


class BillError(Exception):
    code = "invalid"
    default_detail = "This action isn't possible."

    def __init__(self, detail=None):
        self.detail = detail or self.default_detail
        super().__init__(self.detail)


class InvalidKind(BillError):
    code = "invalid_kind"
    default_detail = "Choose LUKU or DAWASA."


class InvalidNumber(BillError):
    code = "invalid_number"
    default_detail = "Check the meter or account number."


class AccountNotFound(BillError):
    code = "account_not_found"
    default_detail = "We couldn't find this meter or account."


class ProviderUnavailable(BillError):
    code = "provider_unavailable"
    default_detail = "The bill service isn't answering. Try again in a few minutes."


class AmountOutOfRange(BillError):
    code = "amount_out_of_range"
    default_detail = "This amount isn't allowed."


class NothingToPay(BillError):
    code = "nothing_to_pay"
    default_detail = "There is nothing to pay on this account."


class NotPayable(BillError):
    code = "not_payable"
    default_detail = "This purchase can't be paid."


class PaymentPending(BillError):
    code = "payment_pending"
    default_detail = "A payment for this purchase is already in progress."


class PaymentUnavailable(BillError):
    code = "payment_unavailable"
    default_detail = "Mobile money isn't answering. Try again in a few minutes."


class InvalidProvider(BillError):
    code = "invalid_provider"
    default_detail = "Choose M-Pesa, Airtel Money or Mixx by Yas."


class InvalidPhone(BillError):
    code = "invalid_phone"
    default_detail = "Enter a Tanzanian mobile number."


class LimitReached(BillError):
    code = "limit_reached"
    default_detail = f"You can save up to {SavedAccount.MAX_PER_USER} meters and accounts."


class DuplicateAccount(BillError):
    code = "duplicate"
    default_detail = "This meter or account is already saved."


class ActionRefused(BillError):
    code = "action_refused"


class UnknownAttempt(Exception):
    """No bill payment has this request id (the callback tries the next payment kind)."""


def _now(now):
    return now or timezone.now()


# --- Lookup and amounts (FR-001..FR-004) -------------------------------------------------------


def _clean_number(kind, number):
    if kind not in Kind.values:
        raise InvalidKind()
    number = "".join(ch for ch in (number or "") if not ch.isspace())
    if not number_is_valid(kind, number):
        raise InvalidNumber()
    return number


def lookup(kind, number):
    """Ask the provider who owns ``number`` (and, for DAWASA, what is owed)."""
    number = _clean_number(kind, number)
    try:
        found = provider.get_backend().lookup(kind, number)
    except provider.AccountNotFound as exc:
        raise AccountNotFound() from exc
    except provider.ProviderUnavailable as exc:
        raise ProviderUnavailable() from exc
    return number, found


def _check_amount(kind, amount, outstanding, cfg):
    if not isinstance(amount, int) or isinstance(amount, bool):
        raise AmountOutOfRange()
    if kind == Kind.LUKU:
        if not cfg.luku_min_tsh <= amount <= cfg.luku_max_tsh:
            raise AmountOutOfRange(
                f"Buy between TSh {cfg.luku_min_tsh:,} and TSh {cfg.luku_max_tsh:,}."
            )
        return
    if not outstanding:
        raise NothingToPay()
    low = min(cfg.dawasa_min_tsh, outstanding)
    if not low <= amount <= outstanding:
        raise AmountOutOfRange(f"Pay between TSh {low:,} and TSh {outstanding:,}.")


def _wallet(provider_code, payer_phone):
    if provider_code not in WALLET_CODES:
        raise InvalidProvider()
    try:
        return normalize_tz_phone(payer_phone or "")
    except _BadPhone as exc:
        raise InvalidPhone() from exc


def _collect(purchase, method, phone):
    payment = BillPayment.objects.create(
        purchase=purchase, direction=D.COLLECT, method=method, payer_phone=phone,
        amount_tsh=purchase.total_tsh,
    )
    try:
        ref = gateway.get_backend().collect(payment)
    except (gateway.GatewayUnavailable, gateway.GatewayRejected) as exc:
        raise PaymentUnavailable() from exc
    if ref:
        payment.provider_ref = str(ref)[:64]
        payment.save(update_fields=["provider_ref"])
    return payment


def create_purchase(user, kind, number, amount_tsh, provider_code, payer_phone, now=None):
    """Look up, check the amount, create the purchase and start the wallet collect (atomic:
    a gateway failure saves nothing)."""
    phone = _wallet(provider_code, payer_phone)
    number, found = lookup(kind, number)
    cfg = BillSettings.current()
    _check_amount(kind, amount_tsh, found.outstanding_tsh, cfg)
    with transaction.atomic():
        purchase = BillPurchase.objects.create(
            user=user, kind=kind, number=number, customer_name=found.customer_name[:120],
            outstanding_tsh=found.outstanding_tsh, amount_tsh=amount_tsh, fee_tsh=cfg.fee_tsh,
            total_tsh=amount_tsh + cfg.fee_tsh,
        )
        _collect(purchase, provider_code, phone)
    SavedAccount.objects.filter(user=user, kind=kind, number=number).update(
        customer_name=found.customer_name[:120]
    )
    return purchase


def start_payment(purchase, user, provider_code, payer_phone, now=None):
    """Pay again after a failed payment, or replace a collect the tenant ignored."""
    now = _now(now)
    phone = _wallet(provider_code, payer_phone)
    with transaction.atomic():
        purchase = BillPurchase.objects.select_for_update().get(pk=purchase.pk, user=user)
        if purchase.status not in (S.AWAITING_PAYMENT, S.PAYMENT_FAILED):
            raise NotPayable()
        pending = list(
            BillPayment.objects.select_for_update().filter(
                purchase=purchase, direction=D.COLLECT, status=PS.PENDING
            )
        )
        if any(p.created_at > now - REPLACEABLE_AFTER for p in pending):
            raise PaymentPending()
        for p in pending:
            p.status, p.error, p.resolved_at = PS.CLOSED, "Replaced by a new payment.", now
            p.save(update_fields=["status", "error", "resolved_at"])
        purchase.status = S.AWAITING_PAYMENT
        purchase.save(update_fields=["status"])
        _collect(purchase, provider_code, phone)
    return purchase


# --- Payment results (shared callback, research R4) -------------------------------------------


def apply_result(request_id, ok, *, provider_ref="", amount_tsh=None, error="", now=None):
    """Apply a provider outcome to a bill payment. Returns applied / duplicate / refunded."""
    now = _now(now)
    try:
        purchase_id = (
            BillPayment.objects.filter(request_id=request_id).values_list("purchase_id", flat=True).first()
        )
    except (ValidationError, ValueError) as exc:
        raise UnknownAttempt(str(request_id)) from exc
    if purchase_id is None:
        raise UnknownAttempt(str(request_id))
    with transaction.atomic():
        purchase = BillPurchase.objects.select_for_update().get(pk=purchase_id)
        payment = BillPayment.objects.select_for_update().get(request_id=request_id)
        late = ok and payment.direction == D.COLLECT and payment.status == PS.CLOSED
        if payment.status != PS.PENDING and not late:
            payment.duplicate_results += 1
            payment.save(update_fields=["duplicate_results"])
            logger.info("Duplicate result for bill payment %s ignored", request_id)
            return "duplicate"
        payment.status = PS.SUCCEEDED if ok else PS.FAILED
        payment.resolved_at = now
        payment.provider_ref = (provider_ref or payment.provider_ref)[:64]
        payment.error = "" if ok else (error or "")[:300]
        if ok and payment.direction == D.COLLECT:
            payment.received_amount_tsh = payment.amount_tsh if amount_tsh is None else amount_tsh
        payment.save()

        if payment.direction == D.REFUND:
            if purchase.status == S.REFUND_PENDING:
                purchase.status = S.REFUNDED if ok else S.REFUND_FAILED
                purchase.refunded_at = now if ok else None
                purchase.save(update_fields=["status", "refunded_at"])
                if ok:
                    _tell_tenant(purchase, "bill_refunded", K.BILL_REFUNDED, total_tsh=payment.amount_tsh)
            return "applied"
        if not ok:
            if purchase.status == S.AWAITING_PAYMENT:
                purchase.status = S.PAYMENT_FAILED
                purchase.save(update_fields=["status"])
            return "applied"

        received = payment.received_amount_tsh
        payable = purchase.status in (S.AWAITING_PAYMENT, S.PAYMENT_FAILED)
        if late or not payable or received != payment.amount_tsh:
            # A replaced attempt, a purchase already paid, or the wrong amount: never keep it.
            if received != payment.amount_tsh and not late:
                payment.error = f"Amount mismatch: expected {payment.amount_tsh}, received {received}."
                payment.save(update_fields=["error"])
            if received:
                if payable:
                    purchase.status = S.REFUND_PENDING
                    purchase.save(update_fields=["status"])
                _refund(payment, received)
            return "refunded"
        purchase.status = S.PAID
        purchase.paid_at = now
        purchase.save(update_fields=["status", "paid_at"])
        purchase_pk = purchase.pk
        transaction.on_commit(lambda: deliver(purchase_pk))
    return "applied"


# --- Delivery (FR-005..FR-007) -----------------------------------------------------------------


def deliver(purchase_id, *, staff=None, now=None):
    """Buy the token / post the payment. Runs on commit after payment, or as a staff retry."""
    now = _now(now)
    with transaction.atomic():
        purchase = BillPurchase.objects.select_for_update().get(pk=purchase_id)
        allowed = (S.PAID, S.DELIVERY_FAILED) if staff is not None else (S.PAID,)
        if purchase.status not in allowed:
            if staff is not None:
                raise ActionRefused("Only purchases whose delivery failed, and not refunded, can be retried.")
            return purchase
        purchase.delivery_attempts += 1
        try:
            result = provider.get_backend().deliver(purchase)
        except (provider.ProviderUnavailable, provider.DeliveryRejected) as exc:
            logger.warning("Bill delivery failed for purchase %s: %s", purchase.pk, exc)
            purchase.status = S.DELIVERY_FAILED
            purchase.delivery_error = (f"Attempt {purchase.delivery_attempts}: {exc}")[:300]
            if purchase.refund_due_at is None:
                minutes = BillSettings.current().delivery_retry_minutes
                purchase.refund_due_at = now + timedelta(minutes=minutes)
            purchase.save(update_fields=["status", "delivery_attempts", "delivery_error", "refund_due_at"])
            return purchase
        purchase.status = S.DELIVERED
        purchase.delivered_at = now
        purchase.token = result.token[:32]
        purchase.units = result.units[:16]
        purchase.receipt = result.receipt[:40]
        purchase.delivery_error = ""
        purchase.save(update_fields=[
            "status", "delivered_at", "token", "units", "receipt", "delivery_attempts", "delivery_error",
        ])
        kind = "luku_delivered" if purchase.kind == Kind.LUKU else "dawasa_delivered"
        _tell_tenant(purchase, kind, K.BILL_DELIVERED)
    return purchase


def retry_delivery(purchase, staff, now=None):
    return deliver(purchase.pk, staff=staff, now=now)


# --- Refunds ------------------------------------------------------------------------------------


def _refund(collect, amount):
    refund = BillPayment.objects.create(
        purchase_id=collect.purchase_id, direction=D.REFUND, method=collect.method,
        payer_phone=collect.payer_phone, amount_tsh=amount,
    )
    transaction.on_commit(lambda: _send_refund(refund.pk))
    return refund


def _send_refund(payment_id):
    payment = BillPayment.objects.get(pk=payment_id)
    try:
        ref = gateway.get_backend().refund(payment)
    except Exception as exc:  # provider down or refused: record it; staff retry
        logger.exception("Bill refund request failed for %s", payment.request_id)
        apply_result(payment.request_id, False, error=str(exc) or exc.__class__.__name__)
        return
    if ref:
        BillPayment.objects.filter(pk=payment.pk).update(provider_ref=str(ref)[:64])


def _paid_collect(purchase):
    return (
        purchase.payments.filter(direction=D.COLLECT, status=PS.SUCCEEDED)
        .order_by("-resolved_at", "-id").first()
    )


def process(now=None):
    """Refund every failed delivery whose retry window has passed. Idempotent."""
    now = _now(now)
    due = BillPurchase.objects.filter(status=S.DELIVERY_FAILED, refund_due_at__lte=now).values_list(
        "pk", flat=True
    )
    count = 0
    for pk in list(due):
        with transaction.atomic():
            purchase = BillPurchase.objects.select_for_update().get(pk=pk)
            if purchase.status != S.DELIVERY_FAILED or purchase.refund_due_at > now:
                continue
            collect = _paid_collect(purchase)
            purchase.status = S.REFUND_PENDING
            purchase.save(update_fields=["status"])
            _refund(collect, collect.received_amount_tsh or collect.amount_tsh)
            count += 1
    return count


def retry_refund(purchase, staff):
    with transaction.atomic():
        purchase = BillPurchase.objects.select_for_update().get(pk=purchase.pk)
        if purchase.status != S.REFUND_FAILED:
            raise ActionRefused("Only failed refunds can be retried.")
        failed = purchase.payments.filter(direction=D.REFUND, status=PS.FAILED).order_by("-id").first()
        purchase.status = S.REFUND_PENDING
        purchase.save(update_fields=["status"])
        refund = BillPayment.objects.create(
            purchase=purchase, direction=D.REFUND, method=failed.method, payer_phone=failed.payer_phone,
            amount_tsh=failed.amount_tsh, created_by=staff,
        )
        transaction.on_commit(lambda: _send_refund(refund.pk))
    return refund


def record_manual_refund(purchase, staff, reference, now=None):
    """Staff paid the tenant back outside the gateway; record it with the transfer reference."""
    now = _now(now)
    reference = (reference or "").strip()
    if not reference:
        raise ActionRefused("Enter the reference of the refund you made.")
    with transaction.atomic():
        purchase = BillPurchase.objects.select_for_update().get(pk=purchase.pk)
        if purchase.status != S.REFUND_FAILED:
            raise ActionRefused("Only failed refunds can be recorded as refunded manually.")
        failed = purchase.payments.filter(direction=D.REFUND, status=PS.FAILED).order_by("-id").first()
        BillPayment.objects.create(
            purchase=purchase, direction=D.REFUND, method=failed.method, payer_phone=failed.payer_phone,
            amount_tsh=failed.amount_tsh, status=PS.MANUAL, provider_ref=reference[:64],
            error=f"Refunded manually by {staff}"[:300], resolved_at=now, created_by=staff,
        )
        purchase.status = S.REFUNDED
        purchase.refunded_at = now
        purchase.save(update_fields=["status", "refunded_at"])
        _tell_tenant(purchase, "bill_refunded", K.BILL_REFUNDED, total_tsh=failed.amount_tsh)
    return purchase


# --- Saved accounts (FR-009) -------------------------------------------------------------------


def save_account(user, kind, number, nickname):
    nickname = (nickname or "").strip()[:40]
    if not nickname:
        raise BillError("Give it a name.")
    number, found = lookup(kind, number)
    if SavedAccount.objects.filter(user=user, kind=kind, number=number).exists():
        raise DuplicateAccount()
    if SavedAccount.objects.filter(user=user).count() >= SavedAccount.MAX_PER_USER:
        raise LimitReached()
    try:
        return SavedAccount.objects.create(
            user=user, kind=kind, number=number, nickname=nickname, customer_name=found.customer_name[:120]
        )
    except IntegrityError as exc:
        raise DuplicateAccount() from exc


# --- Messages -----------------------------------------------------------------------------------


def _tell_tenant(purchase, kind, log_kind, **ctx):
    purchase_id = purchase.pk
    transaction.on_commit(lambda: _send_tenant(purchase_id, kind, log_kind, ctx))


def _send_tenant(purchase_id, kind, log_kind, ctx):
    from viewings import messaging
    from viewings import services as viewing_services

    purchase = BillPurchase.objects.select_related("user").get(pk=purchase_id)
    lang = lang_or_default(purchase.user.preferred_language)
    body = messages.render(kind, lang, purchase=purchase, **ctx)
    viewing_services._deliver(
        None, log_kind, NotificationLog.Role.TENANT, purchase.user.phone, messaging.SMS, lang, body,
        subject=f"bill:{purchase.pk}",
    )
