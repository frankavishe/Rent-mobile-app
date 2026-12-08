"""Rent-collection management (Phase 6). Every tenancy, month, payment and payout status change
goes through here; views, admin actions, the payment callback and process_rent never set
statuses directly.

Flow: staff start management on a closed deal -> a code goes to the landlord's own phone and staff
enter it -> monthly RentMonths are built -> the tenant is reminded and pays the oldest open month
-> the month splits into the platform fee and the landlord share -> the landlord share is paid out.

Lock order everywhere: tenancy -> month -> payment / payout -> payout attempt.
Gateway calls for refunds and payouts and every message run on commit.
"""
import logging
from datetime import datetime, time, timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from accounts import otp
from accounts.models import OTPCode
from accounts.phone import InvalidPhone as _BadPhone
from accounts.phone import normalize_tz_phone
from deals import bank, payouts
from deals.models import Deal, LandlordPayoutAccount
from deposits import gateway
from viewings.messages import lang_or_default
from viewings.models import NotificationLog

from . import messages, schedule
from .models import (
    ManagedTenancy,
    ManagementSettings,
    RentMonth,
    RentPayment,
    RentPayout,
    RentPayoutAttempt,
)

logger = logging.getLogger("dalali.rent")

T = ManagedTenancy.Status
MS = RentMonth.Status
D = RentPayment.Direction
PM = RentPayment.Method
PS = RentPayment.Status
K = NotificationLog.Kind

# A pending wallet collect can be replaced by a new attempt after this long (the tenant may have
# ignored the PIN prompt); a pending bank transfer can be replaced at once.
REPLACEABLE_AFTER = timedelta(minutes=5)


# --- Errors (codes match contracts/api.md) ----------------------------------------------------


class RentError(Exception):
    code = "invalid"
    default_detail = "This action isn't possible."

    def __init__(self, detail=None):
        self.detail = detail or self.default_detail
        super().__init__(self.detail)


class NotEligible(RentError):
    code = "not_eligible"
    default_detail = "This deal can't be put under management."


class ManagementPaused(RentError):
    code = "management_paused"
    default_detail = "Rent collection for this home is paused."


class NotPayable(RentError):
    code = "not_payable"
    default_detail = "This month can't be paid."


class NotOldest(RentError):
    code = "not_oldest"
    default_detail = "Pay the oldest unpaid month first."


class TooEarly(RentError):
    code = "too_early"
    default_detail = "This month can't be paid yet."


class PaymentPending(RentError):
    code = "payment_pending"
    default_detail = "A payment for this month is already in progress."


class PaymentUnavailable(RentError):
    code = "payment_unavailable"
    default_detail = "The payment service is unavailable. Try again shortly."


class InvalidProvider(RentError):
    code = "invalid_provider"
    default_detail = "Choose M-Pesa, Airtel Money, Mixx by Yas or bank transfer."


class InvalidPhone(RentError):
    code = "invalid_phone"
    default_detail = "Enter a valid Tanzanian mobile number."


class ActionRefused(RentError):
    code = "action_refused"


class UnknownAttempt(Exception):
    pass


# --- Helpers ------------------------------------------------------------------------------------


def _now(now):
    return now or timezone.now()


def _today_eat(now):
    return timezone.localdate(_now(now))


def at_local(day, hour=9):
    """An aware datetime at ``hour``:00 Dar es Salaam time on ``day`` (process_rent --today)."""
    return timezone.make_aware(datetime.combine(day, time(hour)))


def _lock_tenancy(tenancy):
    return ManagedTenancy.objects.select_for_update().get(pk=tenancy.pk)


def _lock_month(month):
    return RentMonth.objects.select_for_update().get(pk=month.pk)


def _load(tenancy_id):
    return ManagedTenancy.objects.select_related(
        "deal", "deal__tenant", "deal__booking", "deal__listing", "deal__listing__landlord",
    ).get(pk=tenancy_id)


# --- Messages -----------------------------------------------------------------------------------


def _tell_tenant(tenancy, kind, log_kind, *, month=None, **ctx):
    tenancy_id, month_id = tenancy.pk, getattr(month, "pk", None)
    transaction.on_commit(lambda: _send_tenant(tenancy_id, month_id, kind, log_kind, ctx))


def _send_tenant(tenancy_id, month_id, kind, log_kind, ctx):
    from viewings import messaging
    from viewings import services as viewing_services

    tenancy = _load(tenancy_id)
    month = RentMonth.objects.get(pk=month_id) if month_id else None
    tenant = tenancy.deal.tenant
    lang = lang_or_default(tenant.preferred_language)
    body = messages.render(kind, lang, tenancy=tenancy, month=month, **ctx)
    viewing_services._deliver(
        tenancy.deal.booking, log_kind, NotificationLog.Role.TENANT, tenant.phone, messaging.SMS, lang, body
    )


def _tell_landlord(tenancy, kind, log_kind, *, to="owner", month=None, **ctx):
    """``to="owner"``: the landlord's own phone and channel (money matters, like Phase 5 payouts).
    ``to="recipient"``: the caretaker when one is recorded, else the landlord (research R11)."""
    tenancy_id, month_id = tenancy.pk, getattr(month, "pk", None)
    transaction.on_commit(lambda: _send_landlord(tenancy_id, month_id, kind, log_kind, to, ctx))


def _send_landlord(tenancy_id, month_id, kind, log_kind, to, ctx):
    from viewings import services as viewing_services

    tenancy = _load(tenancy_id)
    month = RentMonth.objects.get(pk=month_id) if month_id else None
    landlord = tenancy.deal.listing.landlord
    if to == "recipient":
        role, phone, channel, lang = viewing_services.recipient(tenancy.deal.listing)
    else:
        role, phone, channel, lang = (
            NotificationLog.Role.LANDLORD, landlord.phone, landlord.channel, landlord.language
        )
    lang = lang_or_default(lang)
    body = messages.render(kind, lang, tenancy=tenancy, month=month, **ctx)
    viewing_services._deliver(tenancy.deal.booking, log_kind, role, phone, channel, lang, body)


# --- Starting management (US4, research R7/R8) ------------------------------------------------


def eligible_deals():
    """Closed deals whose landlord has a payout account and that are not yet under management."""
    return (
        Deal.objects.filter(status=Deal.Status.CLOSED, management__isnull=True,
                            listing__landlord__payout_account__isnull=False)
        .select_related("tenant", "listing", "listing__landlord")
        .order_by("-closed_at", "-pk")
    )


def suggested_first_due(deal):
    if deal.move_in_date is None:
        return None
    return schedule.default_first_due(deal)


def _landlord_phone(tenancy):
    try:
        return normalize_tz_phone(tenancy.deal.listing.landlord.phone)
    except _BadPhone as exc:
        raise ActionRefused("The landlord's phone number on file is not valid.") from exc


def start_management(deal, staff, *, first_due_date=None, end_date=None, now=None):
    """Create a pending tenancy and SMS the agreement code to the landlord's own phone."""
    now = _now(now)
    with transaction.atomic():
        deal = Deal.objects.select_for_update().select_related("listing__landlord").get(pk=deal.pk)
        if deal.status != Deal.Status.CLOSED:
            raise NotEligible("Only closed deals (signed by both parties) can be managed.")
        if not LandlordPayoutAccount.objects.filter(landlord_id=deal.listing.landlord_id).exists():
            raise NotEligible("Add the landlord's payout account first.")
        if ManagedTenancy.objects.filter(deal=deal).exists():
            raise NotEligible("This deal is already under management.")
        if not deal.rent_tsh:
            raise NotEligible("The deal has no monthly rent.")
        first_due = first_due_date or suggested_first_due(deal)
        if first_due is None:
            raise NotEligible("Enter the first due date (the deal has no move-in date).")
        if end_date is not None and end_date < first_due:
            raise NotEligible("The end date is before the first due date.")
        tenancy = ManagedTenancy.objects.create(
            deal=deal, fee_percent=ManagementSettings.current().fee_percent, rent_tsh=deal.rent_tsh,
            first_due_date=first_due, end_date=end_date, started_by=staff,
        )
        _issue_code(tenancy, now)
    return tenancy


def _issue_code(tenancy, now):
    landlord = tenancy.deal.listing.landlord
    phone = _landlord_phone(tenancy)
    text = messages.render("management_code", lang_or_default(landlord.language), tenancy=tenancy)
    try:
        otp.issue_code(phone, purpose=OTPCode.Purpose.MANAGEMENT, subject_id=tenancy.pk, message=text)
    except otp.OtpRateLimited as exc:
        raise ActionRefused("A code was sent moments ago. Wait a minute before resending.") from exc
    tenancy.code_sent_at = now
    tenancy.save(update_fields=["code_sent_at"])


def resend_code(tenancy, staff, now=None):
    now = _now(now)
    with transaction.atomic():
        tenancy = _lock_tenancy(tenancy)
        if tenancy.status != T.PENDING:
            raise ActionRefused("This tenancy is already confirmed.")
        _issue_code(_load(tenancy.pk), now)
    return tenancy


def confirm_management(tenancy, code, staff, now=None):
    """Staff enter the code the landlord read to them; the schedule starts (R8, R11)."""
    now = _now(now)
    tenancy = _load(tenancy.pk)
    if tenancy.status != T.PENDING:
        raise ActionRefused("This tenancy is already confirmed.")
    otp.check_code(_landlord_phone(tenancy), code, OTPCode.Purpose.MANAGEMENT, subject_id=tenancy.pk)
    with transaction.atomic():
        tenancy = _lock_tenancy(tenancy)
        if tenancy.status != T.PENDING:
            raise ActionRefused("This tenancy is already confirmed.")
        tenancy.status = T.ACTIVE
        tenancy.confirmed_at = now
        tenancy.confirmed_by = staff
        tenancy.save(update_fields=["status", "confirmed_at", "confirmed_by"])
        _build_months(tenancy, now)
        _prerecord_passed(tenancy, now)
        _tell_tenant(tenancy, "tenant_started", K.RENT_STARTED)
        _tell_landlord(tenancy, "landlord_started", K.RENT_STARTED)
    return ManagedTenancy.objects.get(pk=tenancy.pk)


def _horizon(tenancy, now):
    if tenancy.end_date is not None:
        return tenancy.end_date
    # Counted from the first due date when that is still ahead, so a tenancy whose advance
    # months run past the horizon still shows its first months.
    start = max(_today_eat(now), tenancy.first_due_date)
    return schedule.add_months(start, ManagementSettings.current().horizon_months)


def _build_months(tenancy, now):
    """Create missing months up to the horizon. Idempotent; never for ended tenancies."""
    if tenancy.status in (T.PENDING, T.ENDED):
        return 0
    last = tenancy.months.order_by("-period_index").values_list("period_index", flat=True).first()
    index = 0 if last is None else last + 1
    limit = _horizon(tenancy, now)
    created = 0
    while True:
        due = schedule.due_date(tenancy.first_due_date, index)
        if due > limit:
            break
        _, made = RentMonth.objects.get_or_create(
            tenancy=tenancy, period_index=index,
            defaults={"due_date": due, "amount_tsh": tenancy.rent_tsh},
        )
        created += made
        index += 1
    return created


def _passed_offsets(month, today, offsets):
    days = (today - month.due_date).days
    return [o for o in offsets if days >= o]


def _prerecord_passed(tenancy, now):
    """Confirmed late: reminder points already passed are recorded, not sent (spec edge case)."""
    settings_ = ManagementSettings.current()
    today = _today_eat(now)
    for month in tenancy.months.filter(status=MS.OPEN, due_date__lte=today + timedelta(days=-min(settings_.reminder_offsets))):
        passed = _passed_offsets(month, today, settings_.reminder_offsets)
        fields = []
        if passed:
            month.reminders_sent = sorted(set(month.reminders_sent) | set(passed))
            fields.append("reminders_sent")
        if month.days_late(today) >= settings_.landlord_notice_days:
            month.landlord_notice_sent_at = now
            fields.append("landlord_notice_sent_at")
        if fields:
            month.save(update_fields=fields)


def extend_schedules(now=None):
    now = _now(now)
    created = 0
    for pk in ManagedTenancy.objects.filter(status__in=[T.ACTIVE, T.PAUSED], end_date__isnull=True).values_list("pk", flat=True):
        with transaction.atomic():
            tenancy = ManagedTenancy.objects.select_for_update().get(pk=pk)
            created += _build_months(tenancy, now)
    return created


# --- Reminders and the overdue notice (US5, research R11) ---------------------------------------


def process(now=None):
    """process_rent: extend schedules, then send due reminders and overdue notices once each."""
    now = _now(now)
    today = _today_eat(now)
    settings_ = ManagementSettings.current()
    offsets = sorted(settings_.reminder_offsets)
    counts = {"months_added": extend_schedules(now), "reminders": 0, "landlord_notices": 0}
    horizon = today - timedelta(days=offsets[0]) if offsets else today
    ids = list(
        RentMonth.objects.filter(
            status=MS.OPEN, tenancy__status=T.ACTIVE, due_date__lte=horizon,
        ).values_list("pk", flat=True)
    )
    for pk in ids:
        with transaction.atomic():
            month = (
                RentMonth.objects.select_for_update(skip_locked=True)
                .filter(pk=pk, status=MS.OPEN, tenancy__status=T.ACTIVE).first()
            )
            if month is None:
                continue
            tenancy = month.tenancy
            days = (today - month.due_date).days
            passed = _passed_offsets(month, today, offsets)
            new = [o for o in passed if o not in month.reminders_sent]
            fields = []
            if new:
                latest = max(new)
                kind = "tenant_reminder_before" if latest < 0 else (
                    "tenant_reminder_due" if latest == 0 else "tenant_reminder_late"
                )
                _tell_tenant(tenancy, kind, K.RENT_REMINDER, month=month, days=abs(days))
                month.reminders_sent = sorted(set(month.reminders_sent) | set(passed))
                fields.append("reminders_sent")
                counts["reminders"] += 1
            if days >= settings_.landlord_notice_days and month.landlord_notice_sent_at is None:
                _tell_landlord(tenancy, "landlord_overdue", K.RENT_OVERDUE, to="recipient", month=month, days=days)
                month.landlord_notice_sent_at = now
                fields.append("landlord_notice_sent_at")
                counts["landlord_notices"] += 1
            if fields:
                month.save(update_fields=fields)
    return counts


# --- Paying a month (US5, research R9) ----------------------------------------------------------


def oldest_open(tenancy):
    return tenancy.months.filter(status=MS.OPEN).order_by("period_index").first()


def payability(month, tenancy, oldest, now=None):
    """None when the month can be paid now, else the RentError class that refuses it."""
    if month.status != MS.OPEN:
        return NotPayable
    if tenancy.status in (T.PAUSED, T.PENDING):
        return ManagementPaused
    if oldest is not None and oldest.pk != month.pk:
        return NotOldest
    today = _today_eat(now)
    # One month ahead of today's cycle at most: the oldest open month or the next one due.
    if month.due_date > schedule.add_months(today, 1):
        return TooEarly
    return None


def start_payment(month, tenant, method, payer_phone="", now=None):
    now = _now(now)
    if method not in PM.values:
        raise InvalidProvider()
    phone = ""
    if method != PM.BANK:
        try:
            phone = normalize_tz_phone(payer_phone or "")
        except _BadPhone as exc:
            raise InvalidPhone() from exc
    with transaction.atomic():
        tenancy = ManagedTenancy.objects.select_for_update().get(pk=month.tenancy_id)
        if tenancy.deal.tenant_id != tenant.pk:
            raise RentMonth.DoesNotExist()
        month = _lock_month(month)
        error = payability(month, tenancy, oldest_open(tenancy), now)
        if error is not None:
            raise error()
        pending = list(
            RentPayment.objects.select_for_update().filter(month=month, direction=D.COLLECT, status=PS.PENDING)
        )
        for p in pending:
            if p.method != PM.BANK and p.created_at > now - REPLACEABLE_AFTER:
                raise PaymentPending()
        for p in pending:
            p.status = PS.CLOSED
            p.error = "Replaced by a new payment."
            p.resolved_at = now
            p.save(update_fields=["status", "error", "resolved_at"])
        payment = RentPayment.objects.create(
            month=month, direction=D.COLLECT, method=method, payer_phone=phone, amount_tsh=month.amount_tsh,
        )
        if method == PM.BANK:
            payment.bank_reference = f"RM-{month.pk}-{payment.request_id.hex[:4].upper()}"
            payment.save(update_fields=["bank_reference"])
            bank.get_backend().instructions(payment)
        else:
            try:
                ref = gateway.get_backend().collect(payment)
            except (gateway.GatewayUnavailable, gateway.GatewayRejected) as exc:
                raise PaymentUnavailable() from exc
            if ref:
                payment.provider_ref = str(ref)[:64]
                payment.save(update_fields=["provider_ref"])
    return payment


def bank_instructions(payment):
    return bank.get_backend().instructions(payment) if payment.method == PM.BANK else None


def _mark_paid(month, payment, now):
    tenancy = month.tenancy
    fee, share = schedule.split_fee(month.amount_tsh, tenancy.fee_percent)
    month.status = MS.PAID
    month.paid_at = now
    month.method = payment.method
    month.fee_tsh = fee
    month.landlord_tsh = share
    month.save(update_fields=["status", "paid_at", "method", "fee_tsh", "landlord_tsh"])
    RentPayout.objects.create(month=month, amount_tsh=share)
    _tell_tenant(tenancy, "tenant_receipt", K.RENT_PAID, month=month, amount_tsh=month.amount_tsh)
    month_id = month.pk
    transaction.on_commit(lambda: send_payout(RentMonth(pk=month_id)))


def _refund(collect, amount):
    """Refund ``amount`` to where ``collect`` came from. Bank refunds are completed by staff."""
    refund = RentPayment.objects.create(
        month_id=collect.month_id, direction=D.REFUND, method=collect.method,
        payer_phone=collect.payer_phone, bank_reference=collect.bank_reference,
        amount_tsh=amount, refund_of=collect,
    )
    if refund.method != PM.BANK:
        transaction.on_commit(lambda: _send_refund(refund.pk))
    tenancy = collect.month.tenancy
    _tell_tenant(tenancy, "tenant_refunded", K.RENT_REFUNDED, month=collect.month, amount_tsh=amount)
    return refund


def _send_refund(payment_id):
    payment = RentPayment.objects.get(pk=payment_id)
    try:
        ref = gateway.get_backend().refund(payment)
    except Exception as exc:  # provider down or refused: record it; staff retry
        logger.exception("Rent refund request failed for %s", payment.request_id)
        apply_result(payment.request_id, False, error=str(exc) or exc.__class__.__name__)
        return
    if ref:
        RentPayment.objects.filter(pk=payment.pk).update(provider_ref=str(ref)[:64])


def retry_refund(payment, staff):
    with transaction.atomic():
        payment = RentPayment.objects.select_for_update().select_related("month__tenancy").get(pk=payment.pk)
        if payment.direction != D.REFUND or payment.status != PS.FAILED or payment.method == PM.BANK:
            raise ActionRefused("Only failed mobile-money refunds can be retried.")
        refund = RentPayment.objects.create(
            month_id=payment.month_id, direction=D.REFUND, method=payment.method,
            payer_phone=payment.payer_phone, amount_tsh=payment.amount_tsh,
            refund_of=payment.refund_of,
        )
        transaction.on_commit(lambda: _send_refund(refund.pk))
    return refund


def mark_refunded_manually(payment, staff, reference, now=None):
    now = _now(now)
    reference = (reference or "").strip()
    if not reference:
        raise ActionRefused("Enter the bank reference of the refund.")
    with transaction.atomic():
        payment = RentPayment.objects.select_for_update().get(pk=payment.pk)
        if payment.direction != D.REFUND or payment.method != PM.BANK or payment.status != PS.PENDING:
            raise ActionRefused("Only pending bank-transfer refunds can be marked as refunded.")
        payment.status = PS.MANUAL
        payment.provider_ref = reference[:64]
        payment.resolved_at = now
        payment.error = f"Refunded manually by {staff}"[:300]
        payment.save(update_fields=["status", "provider_ref", "resolved_at", "error"])
    return payment


# --- Payout (US5) -------------------------------------------------------------------------------


def send_payout(month, staff=None, now=None):
    """Send the landlord share of a paid month. Without a payout account it waits for details."""
    with transaction.atomic():
        month = RentMonth.objects.select_for_update().select_related("tenancy__deal__listing").get(pk=month.pk)
        payout = RentPayout.objects.select_for_update().filter(month=month).first()
        if month.status != MS.PAID or payout is None:
            raise ActionRefused("Only months paid in the app are paid out.")
        if payout.status in (RentPayout.Status.PENDING, RentPayout.Status.PAID_OUT) and payout.attempts.exists():
            raise ActionRefused("This payout is already pending or paid.")
        account = LandlordPayoutAccount.objects.filter(
            landlord_id=month.tenancy.deal.listing.landlord_id
        ).first()
        if account is None:
            payout.status = RentPayout.Status.NEEDS_DETAILS
            payout.save(update_fields=["status"])
            return None
        wallet = account.kind == LandlordPayoutAccount.Kind.WALLET
        attempt = RentPayoutAttempt.objects.create(
            payout=payout, amount_tsh=payout.amount_tsh, created_by=staff,
            destination_kind=account.kind,
            destination_provider=account.wallet_provider if wallet else "",
            destination_phone=account.wallet_phone if wallet else "",
            destination_bank="" if wallet else account.bank_name,
            destination_account_name="" if wallet else account.account_name,
            destination_account_number="" if wallet else account.account_number,
        )
        payout.status = RentPayout.Status.PENDING
        payout.save(update_fields=["status"])
        transaction.on_commit(lambda: _send_payout(attempt.pk))
    return attempt


def _send_payout(attempt_id):
    attempt = RentPayoutAttempt.objects.get(pk=attempt_id)
    try:
        ref = payouts.get_backend().send(attempt)
    except Exception as exc:  # provider down: record the failure for staff to retry
        logger.exception("Rent payout request failed for %s", attempt.request_id)
        apply_result(attempt.request_id, False, error=str(exc) or exc.__class__.__name__)
        return
    if ref:
        RentPayoutAttempt.objects.filter(pk=attempt.pk).update(provider_ref=str(ref)[:64])


def retry_payout(month, staff, now=None):
    payout = RentPayout.objects.filter(month_id=month.pk).first()
    if payout is None or payout.status not in (RentPayout.Status.FAILED, RentPayout.Status.NEEDS_DETAILS):
        raise ActionRefused("Only failed payouts or payouts waiting for details can be retried.")
    return send_payout(month, staff, now)


# --- Staff tools (US6, research R12) ------------------------------------------------------------


def _reason(reason, what="a reason"):
    reason = (reason or "").strip()
    if not reason:
        raise ActionRefused(f"Enter {what}.")
    return reason[:300]


def pause(tenancy, staff, reason, now=None):
    now = _now(now)
    reason = _reason(reason)
    with transaction.atomic():
        tenancy = _lock_tenancy(tenancy)
        if tenancy.status != T.ACTIVE:
            raise ActionRefused("Only active management can be paused.")
        tenancy.status = T.PAUSED
        tenancy.paused_at, tenancy.paused_by, tenancy.pause_reason = now, staff, reason
        tenancy.save(update_fields=["status", "paused_at", "paused_by", "pause_reason"])
        _tell_tenant(tenancy, "tenant_paused", K.RENT_PAUSED)
    return tenancy


def resume(tenancy, staff, reason, now=None):
    now = _now(now)
    reason = _reason(reason)
    with transaction.atomic():
        tenancy = _lock_tenancy(tenancy)
        if tenancy.status != T.PAUSED:
            raise ActionRefused("Only paused management can be resumed.")
        tenancy.status = T.ACTIVE
        tenancy.resumed_at, tenancy.resumed_by, tenancy.resume_reason = now, staff, reason
        tenancy.save(update_fields=["status", "resumed_at", "resumed_by", "resume_reason"])
        _build_months(tenancy, now)
        _tell_tenant(tenancy, "tenant_resumed", K.RENT_RESUMED)
    return tenancy


def end_management(tenancy, staff, reason, *, cancel_open_months, now=None):
    now = _now(now)
    reason = _reason(reason)
    with transaction.atomic():
        tenancy = _lock_tenancy(tenancy)
        if tenancy.status not in (T.ACTIVE, T.PAUSED, T.PENDING):
            raise ActionRefused("Management has already ended.")
        was_pending = tenancy.status == T.PENDING
        tenancy.status = T.ENDED
        tenancy.ended_at, tenancy.ended_by, tenancy.end_reason = now, staff, reason
        tenancy.cancelled_open_months = bool(cancel_open_months)
        tenancy.save(update_fields=["status", "ended_at", "ended_by", "end_reason", "cancelled_open_months"])
        if cancel_open_months:
            for month in RentMonth.objects.select_for_update().filter(tenancy=tenancy, status=MS.OPEN):
                month.status = MS.CANCELLED
                month.cancelled_at, month.cancelled_by = now, staff
                month.save(update_fields=["status", "cancelled_at", "cancelled_by"])
        if not was_pending:
            _tell_tenant(tenancy, "tenant_ended", K.RENT_ENDED)
            _tell_landlord(tenancy, "landlord_ended", K.RENT_ENDED)
    return tenancy


def record_offline_payment(month, staff, note, now=None):
    now = _now(now)
    note = _reason(note, "a note (who paid, how and when)")
    with transaction.atomic():
        _lock_tenancy(month.tenancy)
        month = _lock_month(month)
        if month.status != MS.OPEN:
            raise ActionRefused("Only open months can be recorded as paid outside the app.")
        if RentPayment.objects.filter(month=month, direction=D.COLLECT, status=PS.PENDING).exists():
            raise ActionRefused("An in-app payment for this month is pending; wait for its result.")
        month.status = MS.PAID_OUTSIDE
        month.method = RentMonth.Method.OUTSIDE
        month.paid_at = now
        month.outside_note, month.outside_by = note, staff
        month.save(update_fields=["status", "method", "paid_at", "outside_note", "outside_by"])
    return month


# --- Payment callback (research R10) ------------------------------------------------------------


def apply_result(request_id, ok, *, provider_ref="", amount_tsh=None, error="", now=None):
    """Apply a provider outcome to a rent payment or rent payout attempt. Returns the result."""
    now = _now(now)
    try:
        payment = RentPayment.objects.filter(request_id=request_id).values_list("pk", flat=True).first()
        attempt = None
        if payment is None:
            attempt = RentPayoutAttempt.objects.filter(request_id=request_id).values_list("pk", flat=True).first()
    except (ValidationError, ValueError) as exc:
        raise UnknownAttempt(str(request_id)) from exc
    if payment is not None:
        return _payment_result(payment, ok, provider_ref, amount_tsh, error, now)
    if attempt is not None:
        return _payout_result(attempt, ok, provider_ref, error, now)
    raise UnknownAttempt(str(request_id))


def _payment_result(payment_id, ok, provider_ref, amount_tsh, error, now):
    with transaction.atomic():
        tenancy_id = RentPayment.objects.filter(pk=payment_id).values_list("month__tenancy_id", flat=True).get()
        ManagedTenancy.objects.select_for_update().get(pk=tenancy_id)
        month_id = RentPayment.objects.filter(pk=payment_id).values_list("month_id", flat=True).get()
        month = RentMonth.objects.select_for_update().select_related("tenancy").get(pk=month_id)
        payment = RentPayment.objects.select_for_update().get(pk=payment_id)
        late = ok and payment.direction == D.COLLECT and payment.status == PS.CLOSED
        if payment.status != PS.PENDING and not late:
            payment.duplicate_results += 1
            payment.save(update_fields=["duplicate_results"])
            logger.info("Duplicate result for rent payment %s ignored", payment.request_id)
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
        if late or month.status != MS.OPEN or received != payment.amount_tsh:
            # A replaced attempt, a month paid another way or cancelled, or the wrong amount:
            # never keep the money (R9).
            if received != payment.amount_tsh and not late and month.status == MS.OPEN:
                payment.error = f"Amount mismatch: expected {payment.amount_tsh}, received {received}."
                payment.save(update_fields=["error"])
            if received:
                _refund(payment, received)
            return "refunded"
        _mark_paid(month, payment, now)
    return "applied"


def _payout_result(attempt_id, ok, provider_ref, error, now):
    with transaction.atomic():
        month_id = RentPayoutAttempt.objects.filter(pk=attempt_id).values_list("payout__month_id", flat=True).get()
        tenancy_id = RentMonth.objects.filter(pk=month_id).values_list("tenancy_id", flat=True).get()
        tenancy = ManagedTenancy.objects.select_for_update().get(pk=tenancy_id)
        month = RentMonth.objects.select_for_update().get(pk=month_id)
        payout = RentPayout.objects.select_for_update().get(month=month)
        attempt = RentPayoutAttempt.objects.select_for_update().get(pk=attempt_id)
        if attempt.status != RentPayoutAttempt.Status.PENDING:
            attempt.duplicate_results += 1
            attempt.save(update_fields=["duplicate_results"])
            return "duplicate"
        attempt.status = RentPayoutAttempt.Status.SUCCEEDED if ok else RentPayoutAttempt.Status.FAILED
        attempt.resolved_at = now
        attempt.provider_ref = (provider_ref or attempt.provider_ref)[:64]
        attempt.error = "" if ok else (error or "")[:300]
        attempt.save()
        payout.status = RentPayout.Status.PAID_OUT if ok else RentPayout.Status.FAILED
        payout.save(update_fields=["status"])
        if ok:
            _tell_landlord(tenancy, "landlord_payout", K.RENT_PAYOUT, month=month)
    return "applied"
