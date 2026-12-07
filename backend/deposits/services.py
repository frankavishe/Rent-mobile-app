"""Deposit workflow (Phase 4). Every deposit status change goes through here.

Booking statuses stay owned by ``viewings.services``; it calls these functions for the money
side of each booking event (research R6). The one call the other way, settling a payment,
reaches ``viewings.services.payment_settled`` through a function-level import (research R4).

Lock order everywhere: booking -> deposit -> attempt.
"""
import logging

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from viewings import messages, messaging
from viewings.models import NotificationLog, ViewingBooking

from . import gateway
from .models import Deposit, DepositSettings, PaymentAttempt, RentCredit

logger = logging.getLogger("dalali.deposits")

S = Deposit.Status
A = PaymentAttempt


class DepositActionRefused(Exception):
    """A staff or system action that doesn't apply to the deposit's current status."""


class UnknownAttempt(Exception):
    pass


CREDIT_IN_USE = "Credit is reserved or used by a deal."


# --- Read helpers ------------------------------------------------------------------------------

TENANT_STATUS = {
    S.REFUND_PENDING: "refund_in_progress",
    S.REFUND_FAILED: "refund_in_progress",
}


def tenant_status(deposit) -> str:
    """The status label tenants see: they never see refund_pending vs refund_failed."""
    return TENANT_STATUS.get(deposit.status, deposit.status)


def mask_phone(phone: str) -> str:
    return f"•••• {phone[-3:]}" if phone else ""


def credit_total(tenant) -> int:
    from django.db.models import Sum

    total = RentCredit.objects.filter(
        tenant=tenant, voided_at__isnull=True, used_at__isnull=True
    ).aggregate(total=Sum("amount_tsh"))["total"]
    return total or 0


def available_credits(tenant, listing):
    """Credits a new deal offer on ``listing`` may reserve (Phase 5, research R9)."""
    return RentCredit.objects.filter(
        tenant=tenant, listing=listing, voided_at__isnull=True, deal__isnull=True
    )


def _credit_in_use(deposit) -> bool:
    return RentCredit.objects.filter(
        deposit=deposit, voided_at__isnull=True, deal__isnull=False
    ).exists()


def _now(now):
    return now or timezone.now()


# --- Payment -----------------------------------------------------------------------------------


def start_payment(booking, provider, payer_phone):
    """Create the deposit and its collect attempt and send the payment prompt.

    Called by ``viewings.services.create_booking`` inside its transaction. Gateway errors
    propagate so the whole booking is rolled back (research R4).
    """
    s = DepositSettings.current()
    deposit = Deposit.objects.create(
        booking=booking, tenant_id=booking.tenant_id, listing_id=booking.listing_id,
        amount_tsh=s.amount_tsh, provider=provider, payer_phone=payer_phone,
    )
    attempt = PaymentAttempt.objects.create(
        deposit=deposit, direction=A.Direction.COLLECT, amount_tsh=deposit.amount_tsh
    )
    ref = gateway.get_backend().collect(attempt)
    if ref:
        attempt.provider_ref = str(ref)[:64]
        attempt.save(update_fields=["provider_ref"])
    return deposit


def mark_payment_failed(deposit):
    """Awaiting payment -> payment_failed (hold expired, declined, or tenant cancelled)."""
    if deposit.status == S.AWAITING_PAYMENT:
        deposit.status = S.PAYMENT_FAILED
        deposit.save(update_fields=["status", "updated_at"])


def apply_result(request_id, ok, *, provider_ref="", amount_tsh=None, error="", now=None):
    """Apply a provider outcome to a pending attempt. Idempotent: returns "applied" or "duplicate"."""
    from viewings import services as viewing_services

    now = _now(now)
    try:
        booking_id = (
            PaymentAttempt.objects.filter(request_id=request_id)
            .values_list("deposit__booking_id", flat=True).get()
        )
    except (PaymentAttempt.DoesNotExist, ValidationError, ValueError) as exc:
        raise UnknownAttempt(str(request_id)) from exc

    with transaction.atomic():
        ViewingBooking.objects.select_for_update().get(pk=booking_id)
        deposit = Deposit.objects.select_for_update().get(booking_id=booking_id)
        attempt = PaymentAttempt.objects.select_for_update().get(request_id=request_id)
        if attempt.status != A.Status.PENDING:
            attempt.duplicate_results += 1
            attempt.save(update_fields=["duplicate_results"])
            logger.info("Duplicate result for attempt %s ignored", attempt.request_id)
            return "duplicate"

        attempt.status = A.Status.SUCCEEDED if ok else A.Status.FAILED
        attempt.resolved_at = now
        attempt.provider_ref = (provider_ref or attempt.provider_ref)[:64]
        attempt.received_amount_tsh = amount_tsh if ok else None
        attempt.error = (error or "")[:300]
        attempt.save()

        if attempt.direction == A.Direction.COLLECT:
            _collect_result(deposit, attempt, ok, now, viewing_services)
        else:
            _refund_result(deposit, ok, now)
    return "applied"


def _collect_result(deposit, attempt, ok, now, viewing_services):
    booking = deposit.booking
    if not ok:
        if deposit.status == S.AWAITING_PAYMENT:
            mark_payment_failed(deposit)
            viewing_services.payment_settled(booking, ok=False, now=now)
        return

    received = attempt.received_amount_tsh
    deposit.status = S.HELD
    deposit.held_at = now
    if received is not None and received != deposit.amount_tsh:
        # Money arrived but not the deposit amount: give it back, never confirm (spec edge case).
        deposit.needs_review = True
        deposit.save(update_fields=["status", "held_at", "needs_review", "updated_at"])
        viewing_services.payment_settled(booking, ok=False, now=now)
        _start_refund(deposit, amount=received or deposit.amount_tsh)
        return
    deposit.save(update_fields=["status", "held_at", "updated_at"])
    if not viewing_services.payment_settled(booking, ok=True, now=now):
        # Paid after the hold ended or the tenant cancelled: refund at once (FR-007).
        _start_refund(deposit)


def _refund_result(deposit, ok, now):
    if deposit.status != S.REFUND_PENDING:
        return
    if ok:
        deposit.status = S.REFUNDED
        deposit.settled_at = now
        deposit.save(update_fields=["status", "settled_at", "updated_at"])
        _tell_tenant(deposit, NotificationLog.Kind.REFUNDED)
    else:
        deposit.status = S.REFUND_FAILED
        deposit.save(update_fields=["status", "updated_at"])


# --- Outcomes (research R6, R7) ----------------------------------------------------------------


def _locked(deposit):
    return Deposit.objects.select_for_update().get(pk=deposit.pk)


def _start_refund(deposit, *, amount=None, by=None):
    """Move a locked deposit to refund_pending and send the refund after commit."""
    deposit.status = S.REFUND_PENDING
    if by is not None:
        deposit.settled_by = by
    deposit.save(update_fields=["status", "settled_by", "updated_at"])
    attempt = PaymentAttempt.objects.create(
        deposit=deposit, direction=A.Direction.REFUND, amount_tsh=amount or deposit.amount_tsh
    )
    transaction.on_commit(lambda: _send_refund(attempt.pk))
    return attempt


def _send_refund(attempt_id):
    attempt = PaymentAttempt.objects.select_related("deposit").get(pk=attempt_id)
    try:
        ref = gateway.get_backend().refund(attempt)
    except Exception as exc:  # provider down or refused: record it, staff retry (R7)
        logger.exception("Refund request failed for attempt %s", attempt.request_id)
        apply_result(attempt.request_id, False, error=str(exc) or exc.__class__.__name__)
        return
    if ref:
        PaymentAttempt.objects.filter(pk=attempt.pk).update(provider_ref=str(ref)[:64])


def refund(deposit, *, by=None):
    """Full refund of a held deposit (tenant/staff cancellation, attended)."""
    with transaction.atomic():
        deposit = _locked(deposit)
        if deposit.status != S.HELD:
            raise DepositActionRefused(f"Only held deposits can be refunded (this one is {deposit.status}).")
        return _start_refund(deposit, by=by)


def forfeit(deposit, *, by=None, now=None):
    """No-show: the platform keeps the deposit (clarification 2026-12-04)."""
    with transaction.atomic():
        deposit = _locked(deposit)
        if deposit.status != S.HELD:
            raise DepositActionRefused(f"Only held deposits can be forfeited (this one is {deposit.status}).")
        deposit.status = S.FORFEITED
        deposit.settled_at = _now(now)
        deposit.settled_by = by
        deposit.save(update_fields=["status", "settled_at", "settled_by", "updated_at"])
        _tell_tenant(deposit, NotificationLog.Kind.FORFEITED)
    return deposit


def credit(deposit, *, by=None, now=None):
    """Attended and taking the room: the deposit becomes a rent credit (Phase 5 consumes it)."""
    with transaction.atomic():
        deposit = _locked(deposit)
        if deposit.status != S.HELD:
            raise DepositActionRefused(f"Only held deposits can be credited (this one is {deposit.status}).")
        deposit.status = S.CREDITED
        deposit.settled_at = _now(now)
        deposit.settled_by = by
        deposit.save(update_fields=["status", "settled_at", "settled_by", "updated_at"])
        RentCredit.objects.create(
            deposit=deposit, tenant_id=deposit.tenant_id, listing_id=deposit.listing_id,
            amount_tsh=deposit.amount_tsh,
        )
        _tell_tenant(deposit, NotificationLog.Kind.CREDITED)
    return deposit


# --- Staff (research R7, R8) -------------------------------------------------------------------


def _void_credit(deposit, staff, reason, now):
    RentCredit.objects.filter(deposit=deposit, voided_at__isnull=True).update(
        voided_at=now, voided_by=staff, void_reason=reason[:300]
    )


def retry_refund(deposit, staff):
    with transaction.atomic():
        deposit = _locked(deposit)
        if deposit.status != S.REFUND_FAILED:
            raise DepositActionRefused("Only failed refunds can be retried.")
        last = deposit.attempts.filter(direction=A.Direction.REFUND).order_by("-created_at").first()
        return _start_refund(deposit, amount=last.amount_tsh if last else None, by=staff)


def reverse(deposit, staff, reason, now=None):
    """Forfeited or credited -> refund, with a recorded reason (appeal accepted)."""
    now = _now(now)
    with transaction.atomic():
        deposit = _locked(deposit)
        if deposit.status not in (S.FORFEITED, S.CREDITED):
            raise DepositActionRefused("Only forfeited or credited deposits can be reversed.")
        if _credit_in_use(deposit):
            raise DepositActionRefused(CREDIT_IN_USE)
        _void_credit(deposit, staff, reason, now)
        deposit.staff_note = reason[:300]
        deposit.save(update_fields=["staff_note", "updated_at"])
        return _start_refund(deposit, by=staff)


def report_not_as_advertised(deposit, staff, note, now=None):
    """Flag the deposit's listing for review and refund whatever the platform still holds."""
    now = _now(now)
    with transaction.atomic():
        deposit = _locked(deposit)
        if deposit.status == S.CREDITED and _credit_in_use(deposit):
            raise DepositActionRefused(CREDIT_IN_USE)
        deposit.not_as_advertised = True
        deposit.staff_note = note[:300]
        deposit.settled_by = staff
        deposit.save(update_fields=["not_as_advertised", "staff_note", "settled_by", "updated_at"])
        if deposit.status in (S.HELD, S.FORFEITED, S.CREDITED):
            _void_credit(deposit, staff, note, now)
            _start_refund(deposit, by=staff)
    return deposit


# --- Tenant messages (research R10) ------------------------------------------------------------


def _tell_tenant(deposit, kind):
    deposit_id = deposit.pk
    transaction.on_commit(lambda: _send_tenant_message(deposit_id, kind))


def _send_tenant_message(deposit_id, kind):
    from viewings import services as viewing_services

    deposit = Deposit.objects.select_related(
        "tenant", "booking__listing__neighborhood"
    ).get(pk=deposit_id)
    tenant = deposit.tenant
    lang = messages.lang_or_default(tenant.preferred_language)
    amount = deposit.amount_tsh
    if kind == NotificationLog.Kind.REFUNDED:
        last = deposit.attempts.filter(
            direction=A.Direction.REFUND, status=A.Status.SUCCEEDED
        ).order_by("-resolved_at").first()
        amount = last.amount_tsh if last else amount
    body = messages.render(
        kind, lang, booking=deposit.booking, amount_tsh=amount, wallet=deposit.provider
    )
    viewing_services._deliver(
        deposit.booking, kind, NotificationLog.Role.TENANT, tenant.phone, messaging.SMS, lang, body
    )
