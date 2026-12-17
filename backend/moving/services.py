"""Moving trucks (Phase 7, US3/US4). Every move and payment status change goes through here; views,
admin actions, the payment callback and process_addons never set statuses directly.

Flow (research R6): the tenant requests a truck -> staff quote it with a partner mover (price,
commission snapshot, expiry) -> the tenant pays the price by mobile money -> the callback
confirms the exact amount -> booked; the tenant gets the mover's name and phone and the mover an
SMS job sheet. Unpaid quotes expire (``process``); a payment that lands after expiry, after a
re-quote or for the wrong amount is refunded in full. Booked moves can be cancelled by the tenant
until ``cancel_cutoff_hours`` before the window, or by staff with a reason, with a full refund.
US4: staff mark a booked move completed; the mover's share fixed at quote time is paid to the
mover's wallet through ``deals.payouts`` (staff retry failed payouts; never a second success).

Lock order: move -> payment -> payout -> attempt.
"""
import logging
from datetime import timedelta

from django.contrib.gis.geos import Point
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from accounts.phone import InvalidPhone as _BadPhone
from accounts.phone import normalize_tz_phone
from deals import payouts
from deposits import gateway
from rent.schedule import split_fee
from viewings.messages import lang_or_default
from viewings.models import NotificationLog

from . import messages
from .models import (
    WINDOW_TIMES, MovePayment, MovePayout, MovePayoutAttempt, MoveRequest, MovingSettings, Size, Window,
)

logger = logging.getLogger("dalali.moving")

S = MoveRequest.Status
D = MovePayment.Direction
PS = MovePayment.Status
PO = MoveRequest.PayoutStatus
AS = MovePayoutAttempt.Status
K = NotificationLog.Kind
WALLET_CODES = ("mpesa", "airtel", "mixx")

# A pending wallet collect can be replaced after this long (the tenant ignored the PIN prompt).
REPLACEABLE_AFTER = timedelta(minutes=5)


# --- Errors (codes match contracts/api.md) ----------------------------------------------------


class MoveError(Exception):
    code = "invalid"
    default_detail = "This action isn't possible."

    def __init__(self, detail=None):
        self.detail = detail or self.default_detail
        super().__init__(self.detail)


class InvalidDate(MoveError):
    code = "invalid_date"
    default_detail = "Choose a date from tomorrow."


class InvalidWindow(MoveError):
    code = "invalid_window"
    default_detail = "Choose morning, midday or afternoon."


class InvalidSize(MoveError):
    code = "invalid_size"
    default_detail = "Choose Kirikuu or Canter."


class InvalidHelpers(MoveError):
    code = "invalid_helpers"
    default_detail = "Choose how many helpers you need."


class InvalidPoint(MoveError):
    code = "invalid_point"
    default_detail = "Pick the place on the map."


class NotPayable(MoveError):
    code = "not_payable"
    default_detail = "This move can't be paid."


class QuoteExpired(MoveError):
    code = "quote_expired"
    default_detail = "This quote has expired. Ask for a new one."


class PaymentPending(MoveError):
    code = "payment_pending"
    default_detail = "A payment for this move is already in progress."


class PaymentUnavailable(MoveError):
    code = "payment_unavailable"
    default_detail = "Mobile money isn't answering. Try again in a few minutes."


class InvalidProvider(MoveError):
    code = "invalid_provider"
    default_detail = "Choose M-Pesa, Airtel Money or Mixx by Yas."


class InvalidPhone(MoveError):
    code = "invalid_phone"
    default_detail = "Enter a Tanzanian mobile number."


class TooLate(MoveError):
    code = "too_late"
    default_detail = "It's too late to cancel in the app. Please contact support."


class NotCancellable(MoveError):
    code = "not_cancellable"
    default_detail = "This move can't be cancelled."


class ActionRefused(MoveError):
    code = "action_refused"


class UnknownAttempt(Exception):
    """No move payment has this request id (the callback tries the next payment kind)."""


def _now(now):
    return now or timezone.now()


# --- Request (FR: tenant asks for a truck) -----------------------------------------------------


def defaults_for(user):
    """The form defaults: the caller's newest closed-deal home as the destination, or None.

    Only the point is returned: no listing id, landlord or deal data (research R6).
    """
    from deals.models import Deal

    deal = (
        Deal.objects.filter(tenant=user, status=Deal.Status.CLOSED)
        .select_related("listing").order_by("-closed_at", "-id").first()
    )
    cfg = MovingSettings.current()
    destination = None
    if deal is not None and deal.listing.location is not None:
        point = deal.listing.location
        destination = {"lat": round(point.y, 6), "lng": round(point.x, 6)}
    return {
        "destination": destination,
        "sizes": list(Size.values),
        "windows": [
            {"key": key, "start": f"{start:%H:%M}", "end": f"{end:%H:%M}"}
            for key, (start, end) in WINDOW_TIMES.items()
        ],
        "max_days_ahead": cfg.max_days_ahead,
        "max_helpers": cfg.max_helpers,
    }


def _point(value):
    try:
        lat, lng = float(value["lat"]), float(value["lng"])
    except (TypeError, KeyError, ValueError) as exc:
        raise InvalidPoint() from exc
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise InvalidPoint()
    return Point(lng, lat, srid=4326)


def create_request(user, *, size, move_date, window, pickup, destination, helpers=0,
                   pickup_note="", destination_note="", tenant_note="", now=None):
    now = _now(now)
    cfg = MovingSettings.current()
    if size not in Size.values:
        raise InvalidSize()
    if window not in Window.values:
        raise InvalidWindow()
    today = timezone.localdate(now)
    if move_date is None or not today + timedelta(days=1) <= move_date <= today + timedelta(days=cfg.max_days_ahead):
        raise InvalidDate(f"Choose a date from tomorrow up to {cfg.max_days_ahead} days ahead.")
    if not isinstance(helpers, int) or isinstance(helpers, bool) or not 0 <= helpers <= cfg.max_helpers:
        raise InvalidHelpers(f"Choose 0 to {cfg.max_helpers} helpers.")
    return MoveRequest.objects.create(
        user=user, size=size, move_date=move_date, window=window,
        pickup=_point(pickup), pickup_note=(pickup_note or "").strip()[:200],
        destination=_point(destination), destination_note=(destination_note or "").strip()[:200],
        helpers=helpers, tenant_note=(tenant_note or "").strip()[:300],
    )


# --- Quote (staff) ------------------------------------------------------------------------------


def _close_pending(move, now, reason):
    for p in MovePayment.objects.select_for_update().filter(move=move, direction=D.COLLECT, status=PS.PENDING):
        p.status, p.error, p.resolved_at = PS.CLOSED, reason, now
        p.save(update_fields=["status", "error", "resolved_at"])


def send_quote(move, staff, mover, price_tsh, now=None):
    """Quote (or re-quote, before payment) a move with a partner mover. Snapshots the commission."""
    now = _now(now)
    if not isinstance(price_tsh, int) or isinstance(price_tsh, bool) or price_tsh < 1:
        raise ActionRefused("Enter the price in whole TSh.")
    with transaction.atomic():
        move = MoveRequest.objects.select_for_update().get(pk=move.pk)
        if move.status not in (S.REQUESTED, S.QUOTED):
            raise ActionRefused("Only moves waiting for a quote, or quoted and not paid, can be quoted.")
        if not mover.active or move.size not in mover.sizes:
            raise ActionRefused("Choose an active mover who runs this truck size.")
        window_start = move.window_start
        if now >= window_start:
            raise ActionRefused("The move window has already started.")
        cfg = MovingSettings.current()
        commission, share = split_fee(price_tsh, cfg.commission_percent)
        _close_pending(move, now, "Replaced by a new quote.")
        move.status = S.QUOTED
        move.mover = mover
        move.price_tsh = price_tsh
        move.commission_percent = cfg.commission_percent
        move.commission_tsh = commission
        move.mover_share_tsh = share
        move.quoted_at = now
        move.quoted_by = staff
        move.quote_expires_at = min(now + timedelta(hours=cfg.offer_window_hours), window_start)
        move.save()
        _tell_tenant(move, "move_quoted", K.MOVE_QUOTED)
    return move


# --- Payment ------------------------------------------------------------------------------------


def _wallet(provider_code, payer_phone):
    if provider_code not in WALLET_CODES:
        raise InvalidProvider()
    try:
        return normalize_tz_phone(payer_phone or "")
    except _BadPhone as exc:
        raise InvalidPhone() from exc


def start_payment(move, user, provider_code, payer_phone, now=None):
    """Collect the quoted price (atomic: a gateway failure saves nothing)."""
    now = _now(now)
    phone = _wallet(provider_code, payer_phone)
    with transaction.atomic():
        move = MoveRequest.objects.select_for_update().get(pk=move.pk, user=user)
        if move.status == S.QUOTE_EXPIRED:
            raise QuoteExpired()
        if move.status != S.QUOTED:
            raise NotPayable()
        if now >= move.quote_expires_at:
            raise QuoteExpired()
        pending = list(
            MovePayment.objects.select_for_update().filter(move=move, direction=D.COLLECT, status=PS.PENDING)
        )
        if any(p.created_at > now - REPLACEABLE_AFTER for p in pending):
            raise PaymentPending()
        for p in pending:
            p.status, p.error, p.resolved_at = PS.CLOSED, "Replaced by a new payment.", now
            p.save(update_fields=["status", "error", "resolved_at"])
        payment = MovePayment.objects.create(
            move=move, direction=D.COLLECT, method=provider_code, payer_phone=phone, amount_tsh=move.price_tsh,
        )
        try:
            ref = gateway.get_backend().collect(payment)
        except (gateway.GatewayUnavailable, gateway.GatewayRejected) as exc:
            raise PaymentUnavailable() from exc
        if ref:
            payment.provider_ref = str(ref)[:64]
            payment.save(update_fields=["provider_ref"])
    return move


def apply_result(request_id, ok, *, provider_ref="", amount_tsh=None, error="", now=None):
    """Apply a provider outcome to a move payment or mover payout attempt.

    Returns applied / duplicate / refunded."""
    now = _now(now)
    try:
        move_id = MovePayment.objects.filter(request_id=request_id).values_list("move_id", flat=True).first()
        payout_move_id = None
        if move_id is None:
            payout_move_id = (
                MovePayoutAttempt.objects.filter(request_id=request_id)
                .values_list("payout__move_id", flat=True).first()
            )
    except (ValidationError, ValueError) as exc:
        raise UnknownAttempt(str(request_id)) from exc
    if payout_move_id is not None:
        return _payout_result(payout_move_id, request_id, ok, provider_ref, error, now)
    if move_id is None:
        raise UnknownAttempt(str(request_id))
    with transaction.atomic():
        move = MoveRequest.objects.select_for_update().get(pk=move_id)
        payment = MovePayment.objects.select_for_update().get(request_id=request_id)
        late = ok and payment.direction == D.COLLECT and payment.status == PS.CLOSED
        if payment.status != PS.PENDING and not late:
            payment.duplicate_results += 1
            payment.save(update_fields=["duplicate_results"])
            logger.info("Duplicate result for move payment %s ignored", request_id)
            return "duplicate"
        payment.status = PS.SUCCEEDED if ok else PS.FAILED
        payment.resolved_at = now
        payment.provider_ref = (provider_ref or payment.provider_ref)[:64]
        payment.error = "" if ok else (error or "")[:300]
        if ok and payment.direction == D.COLLECT:
            payment.received_amount_tsh = payment.amount_tsh if amount_tsh is None else amount_tsh
        payment.save()

        if payment.direction == D.REFUND or not ok:
            return "applied"

        received = payment.received_amount_tsh
        exact = received == payment.amount_tsh == move.price_tsh
        if late or move.status != S.QUOTED or not exact:
            # Replaced, expired or cancelled before the money arrived, or the wrong amount.
            if not exact and not late:
                payment.error = f"Amount mismatch: expected {move.price_tsh}, received {received}."
                payment.save(update_fields=["error"])
            if received:
                _refund(payment, received)
            return "refunded"
        move.status = S.BOOKED
        move.booked_at = now
        move.save(update_fields=["status", "booked_at", "updated_at"])
        _tell_tenant(move, "move_booked", K.MOVE_BOOKED)
        _tell_mover(move, "move_job", K.MOVE_JOB)
    return "applied"


# --- Refunds ------------------------------------------------------------------------------------


def _refund(collect, amount):
    refund = MovePayment.objects.create(
        move_id=collect.move_id, direction=D.REFUND, method=collect.method,
        payer_phone=collect.payer_phone, amount_tsh=amount,
    )
    transaction.on_commit(lambda: _send_refund(refund.pk))
    return refund


def _send_refund(payment_id):
    payment = MovePayment.objects.get(pk=payment_id)
    try:
        ref = gateway.get_backend().refund(payment)
    except Exception as exc:  # provider down or refused: record it; staff retry
        logger.exception("Move refund request failed for %s", payment.request_id)
        apply_result(payment.request_id, False, error=str(exc) or exc.__class__.__name__)
        return
    if ref:
        MovePayment.objects.filter(pk=payment.pk).update(provider_ref=str(ref)[:64])


def _paid_collect(move):
    return (
        move.payments.filter(direction=D.COLLECT, status=PS.SUCCEEDED)
        .order_by("-resolved_at", "-id").first()
    )


def _refund_paid(move):
    """Refund the collect that booked the move. Returns the amount, or 0 when nothing was paid."""
    collect = _paid_collect(move)
    if collect is None:
        return 0
    amount = collect.received_amount_tsh or collect.amount_tsh
    _refund(collect, amount)
    return amount


# --- Cancel / withdraw / expire -----------------------------------------------------------------


def _mark_cancelled(move, status, by, reason, now):
    move.status = status
    move.cancelled_at = now
    move.cancelled_by = by
    move.cancel_reason = (reason or "")[:300]
    move.save(update_fields=["status", "cancelled_at", "cancelled_by", "cancel_reason", "updated_at"])


def withdraw_by_tenant(move, user, now=None):
    """The tenant drops a move that isn't paid yet (no refund; a late payment is refunded)."""
    now = _now(now)
    with transaction.atomic():
        move = MoveRequest.objects.select_for_update().get(pk=move.pk, user=user)
        if move.status not in (S.REQUESTED, S.QUOTED):
            raise NotCancellable()
        _close_pending(move, now, "Move withdrawn by the tenant.")
        _mark_cancelled(move, S.CANCELLED_TENANT, user, "", now)
    return move


def can_tenant_cancel(move, now=None):
    now = _now(now)
    cutoff = timedelta(hours=MovingSettings.current().cancel_cutoff_hours)
    return move.status == S.BOOKED and now <= move.window_start - cutoff


def cancel_by_tenant(move, user, now=None):
    """Cancel a booked move (until the cut-off) with a full refund; unpaid moves are withdrawn."""
    now = _now(now)
    if move.status in (S.REQUESTED, S.QUOTED):
        return withdraw_by_tenant(move, user, now=now)
    with transaction.atomic():
        move = MoveRequest.objects.select_for_update().get(pk=move.pk, user=user)
        if move.status in (S.REQUESTED, S.QUOTED):
            return withdraw_by_tenant(move, user, now=now)
        if move.status != S.BOOKED:
            raise NotCancellable()
        if not can_tenant_cancel(move, now):
            raise TooLate()
        _mark_cancelled(move, S.CANCELLED_TENANT, user, "", now)
        amount = _refund_paid(move)
        _tell_tenant(move, "move_cancelled", K.MOVE_CANCELLED, refund_tsh=amount)
        _tell_mover(move, "move_cancelled_mover", K.MOVE_CANCELLED)
    return move


def cancel_by_staff(move, staff, reason, now=None):
    """Staff cancel any open move (e.g. the mover can't come). Paid moves are refunded in full."""
    now = _now(now)
    reason = (reason or "").strip()
    if not reason:
        raise ActionRefused("Give the reason for cancelling.")
    with transaction.atomic():
        move = MoveRequest.objects.select_for_update().get(pk=move.pk)
        if move.status not in (S.REQUESTED, S.QUOTED, S.BOOKED):
            raise ActionRefused("Only moves that are not finished can be cancelled.")
        was_booked = move.status == S.BOOKED
        _close_pending(move, now, "Move cancelled by staff.")
        _mark_cancelled(move, S.CANCELLED_STAFF, staff, reason, now)
        amount = _refund_paid(move) if was_booked else 0
        _tell_tenant(move, "move_cancelled", K.MOVE_CANCELLED, refund_tsh=amount, reason=reason)
        if was_booked:
            _tell_mover(move, "move_cancelled_mover", K.MOVE_CANCELLED)
    return move


def process(now=None):
    """Expire unpaid quotes (scheduler, via process_addons). Idempotent."""
    now = _now(now)
    due = MoveRequest.objects.filter(status=S.QUOTED, quote_expires_at__lte=now).values_list("pk", flat=True)
    count = 0
    for pk in list(due):
        with transaction.atomic():
            move = MoveRequest.objects.select_for_update().get(pk=pk)
            if move.status != S.QUOTED or move.quote_expires_at > now:
                continue
            _close_pending(move, now, "Quote expired.")
            move.status = S.QUOTE_EXPIRED
            move.save(update_fields=["status", "updated_at"])
            _tell_tenant(move, "move_expired", K.MOVE_EXPIRED)
            count += 1
    return count


# --- Completion and mover payout (US4, research R5) -----------------------------------------------


def complete(move, staff, now=None):
    """Staff mark a booked move done; the mover's share (fixed at quote time) is paid out."""
    now = _now(now)
    with transaction.atomic():
        move = MoveRequest.objects.select_for_update().get(pk=move.pk)
        if move.status != S.BOOKED:
            raise ActionRefused("Only booked moves can be marked completed.")
        move.status = S.COMPLETED
        move.completed_at = now
        move.completed_by = staff
        move.save(update_fields=["status", "completed_at", "completed_by", "updated_at"])
        MovePayout.objects.create(move=move, amount_tsh=move.mover_share_tsh)
        send_payout(move, staff, now=now)
    return move


def send_payout(move, staff=None, now=None):
    """Send the mover's share to the mover's wallet (copied onto the attempt)."""
    with transaction.atomic():
        move = MoveRequest.objects.select_for_update(of=("self",)).select_related("mover").get(pk=move.pk)
        payout = MovePayout.objects.select_for_update().filter(move=move).first()
        if move.status != S.COMPLETED or payout is None:
            raise ActionRefused("Only completed moves are paid out.")
        if payout.attempts.filter(status__in=(AS.PENDING, AS.SUCCEEDED)).exists():
            raise ActionRefused("This payout is already pending or paid.")
        attempt = MovePayoutAttempt.objects.create(
            payout=payout, amount_tsh=payout.amount_tsh, created_by=staff, destination_kind="wallet",
            destination_provider=move.mover.wallet_provider, destination_phone=move.mover.wallet_phone,
        )
        move.payout_status = PO.PENDING
        move.save(update_fields=["payout_status", "updated_at"])
        transaction.on_commit(lambda: _send_payout(attempt.pk))
    return attempt


def _send_payout(attempt_id):
    attempt = MovePayoutAttempt.objects.get(pk=attempt_id)
    try:
        ref = payouts.get_backend().send(attempt)
    except Exception as exc:  # provider down: record the failure for staff to retry
        logger.exception("Mover payout request failed for %s", attempt.request_id)
        apply_result(attempt.request_id, False, error=str(exc) or exc.__class__.__name__)
        return
    if ref:
        MovePayoutAttempt.objects.filter(pk=attempt.pk).update(provider_ref=str(ref)[:64])


def retry_payout(move, staff, now=None):
    move = MoveRequest.objects.get(pk=move.pk)
    if move.status != S.COMPLETED or move.payout_status != PO.FAILED:
        raise ActionRefused("Only failed mover payouts can be retried.")
    return send_payout(move, staff, now=now)


def _payout_result(move_id, request_id, ok, provider_ref, error, now):
    with transaction.atomic():
        move = MoveRequest.objects.select_for_update().get(pk=move_id)
        MovePayout.objects.select_for_update().get(move=move)
        attempt = MovePayoutAttempt.objects.select_for_update().get(request_id=request_id)
        if attempt.status != AS.PENDING:
            attempt.duplicate_results += 1
            attempt.save(update_fields=["duplicate_results"])
            logger.info("Duplicate result for mover payout %s ignored", request_id)
            return "duplicate"
        attempt.status = AS.SUCCEEDED if ok else AS.FAILED
        attempt.resolved_at = now
        attempt.provider_ref = (provider_ref or attempt.provider_ref)[:64]
        attempt.error = "" if ok else (error or "")[:300]
        attempt.save()
        move.payout_status = PO.PAID_OUT if ok else PO.FAILED
        move.save(update_fields=["payout_status", "updated_at"])
        if ok:
            _tell_mover(move, "mover_payout", K.MOVER_PAYOUT, wallet=attempt.masked_destination())
    return "applied"


# --- Messages -----------------------------------------------------------------------------------


def _tell_tenant(move, kind, log_kind, **ctx):
    move_id = move.pk
    transaction.on_commit(lambda: _send(move_id, kind, log_kind, "tenant", ctx))


def _tell_mover(move, kind, log_kind, **ctx):
    move_id = move.pk
    transaction.on_commit(lambda: _send(move_id, kind, log_kind, "mover", ctx))


def _send(move_id, kind, log_kind, who, ctx):
    from viewings import messaging
    from viewings import services as viewing_services

    move = MoveRequest.objects.select_related("user", "mover").get(pk=move_id)
    if who == "tenant":
        role, phone, lang = NotificationLog.Role.TENANT, move.user.phone, lang_or_default(move.user.preferred_language)
    else:
        if move.mover is None:
            return
        role, phone, lang = NotificationLog.Role.MOVER, move.mover.phone, "sw"
    body = messages.render(kind, lang, move=move, **ctx)
    viewing_services._deliver(None, log_kind, role, phone, messaging.SMS, lang, body, subject=f"move:{move.pk}")
