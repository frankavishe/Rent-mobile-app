"""Rent-split financing (Phase 7, US5/US6). Every application and commission change goes through here.

Flow (research R7–R9): the deal's tenant consents and applies -> the application is sent to the
lender -> the lender's signed decision arrives at ``/financing/callback/`` -> the tenant (who must
have signed the lease) accepts -> a ``lender`` deal collect is created and the lender is asked to
fund it -> the lender confirms on the shared payment callback -> ``deals`` marks the deal paid and
sends ``deal_paid`` -> ``receivers`` set the application funded and record the referral commission.

The platform never lends, computes interest or collects instalments. The lender gets only the
listed fields (R8): never landlord data, the listing's location or the deal reference.
Lock order: tenant -> deal -> application -> deal payment.
"""
import hashlib
import logging
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts.models import User
from deals import identity
from deals import services as deal_services
from deals.models import Deal, DealPayment, Lease, LeaseSignature
from rent.schedule import split_fee
from viewings.messages import lang_or_default
from viewings.models import NotificationLog

from . import lender, messages
from .models import (
    FinancingApplication,
    FinancingSettings,
    IncomeBand,
    IncomeSource,
    ReferralCommission,
)

logger = logging.getLogger("dalali.financing")

A = FinancingApplication.Status
DS = Deal.Status
PS = DealPayment.Status
K = NotificationLog.Kind


# --- Errors (codes match contracts/api.md) ----------------------------------------------------


class FinancingError(Exception):
    code = "invalid"
    default_detail = "This action isn't possible."

    def __init__(self, detail=None):
        self.detail = detail or self.default_detail
        super().__init__(self.detail)


class InvalidInput(FinancingError):
    code = "invalid"
    default_detail = "Choose an income band and an income source."


class ConsentRequired(FinancingError):
    code = "consent_required"
    default_detail = "Agree to share your details with the lender first."


class FinancingUnavailable(FinancingError):
    code = "financing_unavailable"
    default_detail = "Rent-split financing isn't available for this deal."


class ApplicationOpen(FinancingError):
    code = "application_open"
    default_detail = "You already have an open application for this deal."


class LenderUnavailableError(FinancingError):
    code = "lender_unavailable"
    default_detail = "The lender can't be reached right now. Try again later."


class NotAcceptable(FinancingError):
    code = "not_acceptable"
    default_detail = "Only an approved plan can be accepted."


class NotSigned(FinancingError):
    code = "not_signed"
    default_detail = "Sign the lease before accepting the plan."


class OfferExpired(FinancingError):
    code = "offer_expired"
    default_detail = "This offer has expired."


class PaymentPending(FinancingError):
    code = "payment_pending"
    default_detail = "A payment is already in progress. Wait a few minutes."


class NotWithdrawable(FinancingError):
    code = "not_withdrawable"
    default_detail = "This application is already finished."


class UnknownApplication(FinancingError):
    code = "not_found"
    default_detail = "Unknown application."


class InvalidDecision(FinancingError):
    code = "invalid"
    default_detail = "The decision must be approved with a complete plan, or declined."


class FinancingActionRefused(FinancingError):
    code = "action_refused"


def _now(now):
    return now or timezone.now()


# --- Availability and consent -----------------------------------------------------------------


def _paid_collect_exists(deal) -> bool:
    return deal.payments.filter(direction=DealPayment.Direction.COLLECT, status=PS.SUCCEEDED).exists()


def availability(deal, user, now=None) -> bool:
    """Whether ``user`` may apply on ``deal`` now (contracts/api.md ``available``)."""
    now = _now(now)
    settings_ = FinancingSettings.current()
    return (
        settings_.is_available
        and deal.tenant_id == user.pk
        and deal.status in (DS.OFFERED, DS.TENANT_SIGNED)
        and not (deal.offer_expires_at and deal.offer_expires_at <= now)
        and deal.total_tsh > 0
        and not _paid_collect_exists(deal)
    )


def consent_for(lang, settings_=None):
    """(text, version): the exact consent text shown in ``lang`` and its sha256 (R9)."""
    settings_ = settings_ or FinancingSettings.current()
    lang = lang_or_default(lang)
    template = settings_.consent_text_sw if lang == "sw" else settings_.consent_text_en
    text = template.replace("{lender}", settings_.lender_name)
    return text, hashlib.sha256(text.encode()).hexdigest()


def latest_application(deal):
    return FinancingApplication.objects.filter(deal=deal).order_by("-created_at", "-pk").first()


# --- Apply (US5 scenarios 1–2, FR-020/021) ----------------------------------------------------


def lender_payload(application):
    """The only data the lender receives (R8)."""
    deal = application.deal
    user = application.user
    signature = (
        LeaseSignature.objects.filter(
            lease__deal=deal, role=LeaseSignature.Role.TENANT, signed_at__isnull=False,
        )
        .exclude(lease__status=Lease.Status.VOID)
        .first()
    )
    return {
        "application_ref": str(application.ref),
        "full_name": user.full_name,
        "phone": user.phone,
        "verified_name": signature.verified_name if signature else "",
        "nida_masked": identity.mask_nida(signature.nida_number) if signature else "",
        "amount_tsh": application.amount_tsh,
        "advance_months": deal.advance_months,
        "income_band": application.income_band,
        "income_source": application.income_source,
        "employer": application.employer,
    }


def apply(deal, user, *, income_band, income_source, employer="", consent=False, consent_version="",
          language="sw", now=None):
    """Record the consent and send the application to the lender. Nothing is saved if it fails."""
    now = _now(now)
    if income_band not in IncomeBand.values or income_source not in IncomeSource.values:
        raise InvalidInput()
    lang = lang_or_default(language)
    settings_ = FinancingSettings.current()
    text, version = consent_for(lang, settings_)
    if consent is not True or not consent_version or consent_version != version:
        raise ConsentRequired()
    with transaction.atomic():
        deal = Deal.objects.select_for_update().get(pk=deal.pk)
        if not availability(deal, user, now):
            raise FinancingUnavailable()
        if FinancingApplication.objects.filter(deal=deal, status__in=FinancingApplication.OPEN).exists():
            raise ApplicationOpen()
        try:
            with transaction.atomic():
                application = FinancingApplication.objects.create(
                    deal=deal, user=user, lender_name=settings_.lender_name, amount_tsh=deal.total_tsh,
                    income_band=income_band, income_source=income_source,
                    employer=(employer or "").strip()[:120], consent_text=text, consent_language=lang,
                    consented_at=now, commission_percent=settings_.commission_percent,
                )
        except IntegrityError as exc:
            raise ApplicationOpen() from exc
        try:
            ref = lender.get_backend().submit(application, lender_payload(application))
        except lender.LenderUnavailable as exc:
            raise LenderUnavailableError() from exc
        if ref:
            application.lender_ref = str(ref)[:64]
            application.save(update_fields=["lender_ref"])
    return application


# --- Lender decision (scenario 3, FR-022) -----------------------------------------------------


def _plan_values(plan):
    if not isinstance(plan, dict):
        return None
    values = []
    for key in ("instalments", "instalment_tsh", "total_repayable_tsh"):
        value = plan.get(key)
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            return None
        values.append(value)
    return values


def apply_decision(ref, decision, plan=None, lender_ref="", reason="", now=None):
    """Apply the lender's decision once. Returns ``applied``, ``duplicate`` or ``ignored``."""
    now = _now(now)
    if decision not in ("approved", "declined"):
        raise InvalidDecision()
    values = _plan_values(plan) if decision == "approved" else None
    if decision == "approved" and values is None:
        raise InvalidDecision()
    try:
        pk = FinancingApplication.objects.filter(ref=ref).values_list("pk", flat=True).first()
    except (ValidationError, ValueError) as exc:
        raise UnknownApplication() from exc
    if pk is None:
        raise UnknownApplication()
    with transaction.atomic():
        application = FinancingApplication.objects.select_for_update().get(pk=pk)
        if application.decided_at is not None:
            application.decision_duplicates += 1
            application.save(update_fields=["decision_duplicates"])
            return "duplicate"
        if application.status != A.SENT:
            logger.info("Lender decision for %s ignored: application is %s", ref, application.status)
            return "ignored"
        application.decided_at = now
        application.lender_ref = (lender_ref or application.lender_ref)[:64]
        application.decision_reason = (reason or "")[:300]
        if decision == "approved":
            application.status = A.APPROVED
            application.plan_instalments, application.plan_instalment_tsh, application.plan_total_tsh = values
            kind = "finance_approved"
        else:
            application.status = A.DECLINED
            application.closed_at = now
            kind = "finance_declined"
        application.save()
        _tell_tenant(application, kind, K.FINANCE_DECIDED)
    return "applied"


# --- Accept, withdraw, sync (scenarios 4–6) ---------------------------------------------------

DEAL_ERRORS = {
    deal_services.NotSigned: NotSigned,
    deal_services.OfferExpired: OfferExpired,
    deal_services.PaymentInProgress: PaymentPending,
}


def _sync(application, now=None):
    """An accepted plan whose lender collect failed, was replaced or was refunded goes back to
    ``approved``: the tenant may accept again or pay normally. Call with the application locked."""
    if application.status != A.ACCEPTED or application.funding_payment_id is None:
        return application
    payment = DealPayment.objects.get(pk=application.funding_payment_id)
    deal = Deal.objects.get(pk=application.deal_id)
    if payment.status == PS.PENDING:
        return application
    if payment.status == PS.SUCCEEDED and deal.status != DS.TENANT_SIGNED:
        return application  # paid by it (the receiver marks it funded) or the deal moved on
    application.status = A.APPROVED
    application.accepted_at = None
    application.save(update_fields=["status", "accepted_at"])
    return application


def sync(application, now=None):
    with transaction.atomic():
        application = FinancingApplication.objects.select_for_update().get(pk=application.pk)
        return _sync(application, now)


def accept_offer(application, user, now=None):
    """The tenant accepts the lender's plan: create the lender collect and ask the lender to fund."""
    now = _now(now)
    with transaction.atomic():
        # Same order as deals payments: tenant -> deal, then the application.
        User.objects.select_for_update().get(pk=user.pk)
        deal = Deal.objects.select_for_update().get(pk=application.deal_id)
        application = FinancingApplication.objects.select_for_update().get(pk=application.pk)
        if application.user_id != user.pk:
            raise UnknownApplication()
        _sync(application, now)
        if application.status != A.APPROVED:
            raise NotAcceptable()
        if deal.status == DS.OFFERED:
            raise NotSigned()
        try:
            payment = deal_services.start_lender_funding(deal, application.lender_name, now=now)
        except deal_services.DealError as exc:
            raise DEAL_ERRORS.get(type(exc), NotAcceptable)() from exc
        application.status = A.ACCEPTED
        application.accepted_at = now
        application.funding_payment = payment
        application.save(update_fields=["status", "accepted_at", "funding_payment"])
        app_id, payment_id = application.pk, payment.pk
        transaction.on_commit(lambda: _request_funding(app_id, payment_id))
    return application


def _request_funding(application_id, payment_id):
    application = FinancingApplication.objects.get(pk=application_id)
    payment = DealPayment.objects.get(pk=payment_id)
    try:
        lender.get_backend().request_funding(application, payment.request_id, payment.amount_tsh)
    except Exception:  # lender down: close the collect so the plan can be accepted again
        logger.exception("Lender funding request failed for %s", application.ref)
        deal_services.close_lender_collect(payment, "lender funding request failed")
        sync(application)


def withdraw(application, user, now=None):
    """The tenant stops the application. A pending lender collect is closed (a late one is refunded)."""
    now = _now(now)
    with transaction.atomic():
        application = FinancingApplication.objects.select_for_update().get(pk=application.pk)
        if application.user_id != user.pk:
            raise UnknownApplication()
        if not application.is_open:
            raise NotWithdrawable()
        _close(application, A.WITHDRAWN, now)
    return application


def _close(application, status, now):
    """Close an open application; a pending lender collect on it is closed too."""
    if application.funding_payment_id:
        payment = DealPayment.objects.get(pk=application.funding_payment_id)
        if payment.status == PS.PENDING:
            deal_services.close_lender_collect(payment, f"financing {status}", now)
    application.status = status
    application.closed_at = now
    application.save(update_fields=["status", "closed_at"])


# --- Signal handling (called from receivers.py) -----------------------------------------------


def on_deal_paid(deal, payment, now=None):
    """The deal was paid. By the lender: funded + commission. Any other way: close open applications."""
    now = _now(now)
    with transaction.atomic():
        funded = None
        if payment is not None and payment.method == DealPayment.Method.LENDER:
            funded = (
                FinancingApplication.objects.select_for_update()
                .filter(funding_payment_id=payment.pk).first()
            )
        if funded is not None and funded.status != A.FUNDED:
            amount = payment.received_amount_tsh or payment.amount_tsh
            funded.status = A.FUNDED
            funded.funded_at = payment.resolved_at or now
            funded.closed_at = funded.funded_at
            funded.save(update_fields=["status", "funded_at", "closed_at"])
            fee, _ = split_fee(amount, funded.commission_percent)
            ReferralCommission.objects.get_or_create(application=funded, defaults={"amount_tsh": fee})
            _tell_tenant(funded, "finance_funded", K.FINANCE_FUNDED)
        others = FinancingApplication.objects.select_for_update().filter(
            deal_id=deal.pk, status__in=FinancingApplication.OPEN
        )
        if funded is not None:
            others = others.exclude(pk=funded.pk)
        for application in list(others):
            _close(application, A.WITHDRAWN, now)


def on_deal_ended(deal, status, now=None):
    """The deal expired or was cancelled: close open applications and void owed commissions."""
    now = _now(now)
    closed_as = A.EXPIRED if status == DS.EXPIRED else A.WITHDRAWN
    with transaction.atomic():
        for application in list(
            FinancingApplication.objects.select_for_update().filter(
                deal_id=deal.pk, status__in=FinancingApplication.OPEN
            )
        ):
            _close(application, closed_as, now)
        ReferralCommission.objects.filter(
            application__deal_id=deal.pk, status=ReferralCommission.Status.OWED
        ).update(status=ReferralCommission.Status.VOIDED, voided_at=now)


# --- Scheduler (process_addons) ---------------------------------------------------------------


def process(now=None):
    """Expire undecided applications, close ones on finished deals, resync accepted plans. Idempotent."""
    now = _now(now)
    settings_ = FinancingSettings.current()
    cutoff = now - timedelta(hours=settings_.decision_timeout_hours)
    changed = 0
    ids = FinancingApplication.objects.filter(status__in=FinancingApplication.OPEN).values_list("pk", flat=True)
    for pk in list(ids):
        with transaction.atomic():
            application = FinancingApplication.objects.select_for_update().get(pk=pk)
            if not application.is_open:
                continue
            deal = Deal.objects.get(pk=application.deal_id)
            before = application.status
            if deal.status == DS.EXPIRED:
                _close(application, A.EXPIRED, now)
            elif deal.status == DS.CANCELLED:
                _close(application, A.WITHDRAWN, now)
            elif application.status == A.SENT and application.created_at <= cutoff:
                _close(application, A.EXPIRED, now)
            elif application.status in (A.SENT, A.APPROVED) and deal.status not in (DS.OFFERED, DS.TENANT_SIGNED):
                _close(application, A.WITHDRAWN, now)  # paid another way
            else:
                _sync(application, now)
            if application.status != before:
                changed += 1
    return changed


# --- Staff (US6) ------------------------------------------------------------------------------


def mark_commission_received(commission, staff, reference, now=None):
    now = _now(now)
    reference = (reference or "").strip()
    if not reference:
        raise FinancingActionRefused("Enter the lender's payment reference.")
    with transaction.atomic():
        commission = ReferralCommission.objects.select_for_update().get(pk=commission.pk)
        if commission.status != ReferralCommission.Status.OWED:
            raise FinancingActionRefused("Only owed commissions can be marked as received.")
        commission.status = ReferralCommission.Status.RECEIVED
        commission.received_reference = reference[:64]
        commission.received_at = now
        commission.received_by = staff
        commission.save(update_fields=["status", "received_reference", "received_at", "received_by"])
    return commission


# --- Messages ---------------------------------------------------------------------------------


def _tell_tenant(application, kind, log_kind):
    app_id = application.pk
    transaction.on_commit(lambda: _send(app_id, kind, log_kind))


def _send(application_id, kind, log_kind):
    from viewings import messaging
    from viewings import services as viewing_services

    application = FinancingApplication.objects.select_related("user", "deal").get(pk=application_id)
    lang = lang_or_default(application.user.preferred_language)
    body = messages.render(kind, lang, application=application)
    viewing_services._deliver(
        None, log_kind, NotificationLog.Role.TENANT, application.user.phone, messaging.SMS, lang, body,
        subject=f"finance:{application.pk}",
    )
