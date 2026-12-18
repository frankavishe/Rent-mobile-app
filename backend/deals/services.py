"""Deal workflow (Phase 5). Every deal, payment, lease and payout status change goes through here.

Views, admin actions, the payment callback and management commands call these functions and
never set statuses directly. Flow (spec clarifications): staff issue an offer -> the tenant signs
(NIDA + lease code) -> the tenant pays (money held) -> staff collect the landlord's signature ->
the listing is rented, other deals/bookings are withdrawn and the landlord payout is requested.

Lock order everywhere: tenant (for payments) -> deal -> listing -> payment / payout attempt.
Gateway calls for refunds and payouts and every message run on commit.
"""
import logging
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts import otp
from accounts.models import OTPCode, User
from accounts.phone import InvalidPhone as _BadPhone
from accounts.phone import normalize_tz_phone
from deposits import gateway
from deposits import services as deposit_services
from deposits.models import RentCredit
from listings.models import Listing
from viewings import messaging
from viewings.messages import lang_or_default
from viewings.models import NotificationLog, ViewingBooking

from . import bank, identity, messages, payouts, signals
from . import lease as lease_doc
from .models import (
    OPEN_STATUSES,
    Deal,
    DealPayment,
    DealSettings,
    LandlordPayoutAccount,
    Lease,
    LeaseSignature,
    Payout,
    PayoutAttempt,
)

logger = logging.getLogger("dalali.deals")

S = Deal.Status
P = Deal.PayoutStatus
M = DealPayment.Method
D = DealPayment.Direction
PS = DealPayment.Status
K = NotificationLog.Kind

# A pending collect closed by the platform (offer expired, deal cancelled, method replaced).
# A success that still arrives for it is refunded, never applied (late payment).
CLOSED_PREFIX = "Closed by platform: "
# A pending wallet collect can be replaced by a new attempt after this long (the tenant may
# have ignored the PIN prompt); a pending bank transfer can be replaced at once.
REPLACEABLE_AFTER = timedelta(minutes=5)
# Refunds that do not go through the mobile-money gateway: staff make them and record the reference.
MANUAL_REFUND_METHODS = (M.BANK, M.LENDER)


# --- Errors (codes match contracts/api.md) ----------------------------------------------------


class DealError(Exception):
    code = "invalid"
    default_detail = "This action isn't possible."

    def __init__(self, detail=None):
        self.detail = detail or self.default_detail
        super().__init__(self.detail)


class NotAttended(DealError):
    code = "not_attended"
    default_detail = "You can only take a room you have viewed."


class DealExists(DealError):
    code = "deal_exists"
    default_detail = "You already have an open deal for this room."


class InvalidState(DealError):
    code = "invalid_state"
    default_detail = "This deal can't do that now."


class OfferExpired(DealError):
    code = "offer_expired"
    default_detail = "This offer has expired."


class NotSigned(DealError):
    code = "not_signed"
    default_detail = "Sign the lease before paying."


class PaymentInProgress(DealError):
    code = "payment_in_progress"
    default_detail = "A payment is already in progress."


class PaymentUnavailable(DealError):
    code = "payment_unavailable"
    default_detail = "The payment service is unavailable. Try again shortly."


class InvalidProvider(DealError):
    code = "invalid_provider"
    default_detail = "Choose M-Pesa, Airtel Money, Mixx by Yas or bank transfer."


class InvalidPhone(DealError):
    code = "invalid_phone"
    default_detail = "Enter a valid Tanzanian mobile number."


class InvalidNida(DealError):
    code = "invalid_nida"
    default_detail = "A NIDA number has 20 digits."


class NameRequired(DealError):
    code = "name_required"
    default_detail = "Add your full name to your profile first."


class NidaNotFound(DealError):
    code = "nida_not_found"
    default_detail = "No one with that NIDA number was found."


class NidaNameMismatch(DealError):
    code = "nida_name_mismatch"
    default_detail = "The name on this NIDA number doesn't match the name on file."


class IdentityUnavailable(DealError):
    code = "identity_unavailable"
    default_detail = "The NIDA service is unavailable. Try again later."


class NotVerified(DealError):
    code = "not_verified"
    default_detail = "Verify your NIDA number first."


class DealActionRefused(DealError):
    code = "action_refused"


class UnknownAttempt(Exception):
    pass


def _now(now):
    return now or timezone.now()


def _lock(deal):
    return Deal.objects.select_for_update().get(pk=deal.pk)


# --- Read helpers -------------------------------------------------------------------------------


def open_deal_exists(tenant_id, listing_id) -> bool:
    return Deal.objects.filter(tenant_id=tenant_id, listing_id=listing_id, status__in=OPEN_STATUSES).exists()


def can_take_room(booking) -> bool:
    return (
        booking.status == ViewingBooking.Status.ATTENDED
        and booking.listing.status == Listing.Status.VERIFIED
        and not open_deal_exists(booking.tenant_id, booking.listing_id)
    )


def deal_for_booking(booking):
    return Deal.objects.filter(booking=booking).order_by("-created_at").values_list("pk", flat=True).first()


def latest_collect(deal):
    return deal.payments.filter(direction=D.COLLECT).order_by("-created_at", "-id").first()


def latest_refund(deal):
    return deal.payments.filter(direction=D.REFUND).order_by("-created_at", "-id").first()


# --- Messages -----------------------------------------------------------------------------------


def _load(deal_id):
    return Deal.objects.select_related(
        "tenant", "booking", "listing", "listing__landlord", "listing__neighborhood"
    ).get(pk=deal_id)


def _lease_link(deal):
    lease = Lease.objects.filter(deal=deal).first()
    return lease_doc.lease_url(lease) if lease else ""


def _tell_tenant(deal, kind, log_kind, **ctx):
    deal_id = deal.pk
    transaction.on_commit(lambda: _send_tenant(deal_id, kind, log_kind, ctx))


def _send_tenant(deal_id, kind, log_kind, ctx):
    from viewings import services as viewing_services

    deal = _load(deal_id)
    lang = lang_or_default(deal.tenant.preferred_language)
    if kind == "lease_signed":
        ctx = {**ctx, "link": _lease_link(deal)}
    body = messages.render(kind, lang, deal=deal, **ctx)
    viewing_services._deliver(
        deal.booking, log_kind, NotificationLog.Role.TENANT, deal.tenant.phone, messaging.SMS, lang, body
    )


def _tell_landlord(deal, kind, log_kind, **ctx):
    deal_id = deal.pk
    transaction.on_commit(lambda: _send_landlord(deal_id, kind, log_kind, ctx))


def _send_landlord(deal_id, kind, log_kind, ctx):
    from viewings import services as viewing_services

    deal = _load(deal_id)
    landlord = deal.listing.landlord
    lang = lang_or_default(landlord.language)
    if kind == "landlord_lease_signed":
        ctx = {**ctx, "link": _lease_link(deal)}
    body = messages.render(kind, lang, deal=deal, **ctx)
    viewing_services._deliver(
        deal.booking, log_kind, NotificationLog.Role.LANDLORD, landlord.phone, landlord.channel, lang, body
    )


# --- Starting a deal and the offer (US1, research R9/R10) ---------------------------------------


def request_deal(tenant, booking):
    """"Take this room" from an attended viewing."""
    if (
        booking.tenant_id != tenant.pk
        or booking.status != ViewingBooking.Status.ATTENDED
        or booking.listing.status != Listing.Status.VERIFIED
    ):
        raise NotAttended()
    if open_deal_exists(tenant.pk, booking.listing_id):
        raise DealExists()
    try:
        with transaction.atomic():
            return Deal.objects.create(tenant=tenant, listing_id=booking.listing_id, booking=booking)
    except IntegrityError as exc:
        raise DealExists() from exc


def issue_offer(deal, staff, *, move_in_date, advance_months, rent_tsh, now=None):
    """Record the terms agreed with the landlord, reserve the tenant's credit and render the lease."""
    now = _now(now)
    if not 1 <= int(advance_months) <= 12:
        raise DealActionRefused("Advance months must be between 1 and 12.")
    if int(rent_tsh) < 1:
        raise DealActionRefused("Monthly rent must be a positive number of shillings.")
    with transaction.atomic():
        deal = _lock(deal)
        if deal.status not in (S.REQUESTED, S.OFFERED):
            raise DealActionRefused("Offers can only be issued before the tenant signs.")
        if deal.listing.status != Listing.Status.VERIFIED:
            raise DealActionRefused("The listing is no longer verified.")
        settings_ = DealSettings.current()
        RentCredit.objects.filter(deal=deal, used_at__isnull=True).update(deal=None)
        credits = list(
            deposit_services.available_credits(deal.tenant, deal.listing).select_for_update()
        )
        deal.rent_tsh = int(rent_tsh)
        deal.advance_months = int(advance_months)
        deal.move_in_date = move_in_date
        deal.commission_tsh = settings_.commission_for(deal.rent_tsh)
        gross = deal.rent_tsh * deal.advance_months + deal.commission_tsh
        deal.credit_tsh = min(sum(c.amount_tsh for c in credits), gross)
        deal.total_tsh = gross - deal.credit_tsh
        RentCredit.objects.filter(pk__in=[c.pk for c in credits]).update(deal=deal)
        deal.offered_at = now
        deal.offered_by = staff
        deal.offer_expires_at = now + timedelta(hours=settings_.offer_window_hours)
        deal.status = S.OFFERED
        deal.save()
        body_sw, body_en, terms = lease_doc.build_lease(deal)
        Lease.objects.update_or_create(
            deal=deal,
            defaults={
                "body_sw": body_sw, "body_en": body_en, "terms_hash": terms,
                "status": Lease.Status.DRAFT, "locked_at": None, "voided_at": None,
            },
        )
        _tell_tenant(deal, "offer_issued", K.DEAL_OFFER)
    return deal


# --- Signing (US2, research R5/R6) --------------------------------------------------------------


def _verify_identity(nida_raw, expected_name):
    try:
        nida = identity.normalize_nida(nida_raw)
    except ValueError as exc:
        raise InvalidNida() from exc
    try:
        verified = identity.get_backend().lookup(nida, expected_name)
    except identity.IdentityNotFound as exc:
        raise NidaNotFound() from exc
    except identity.IdentityUnavailable as exc:
        raise IdentityUnavailable() from exc
    if not identity.name_matches(verified, expected_name):
        raise NidaNameMismatch()
    return nida, verified


def _check_offer_open(deal, now):
    if deal.status != S.OFFERED:
        raise InvalidState()
    if deal.offer_expires_at and deal.offer_expires_at <= now:
        raise OfferExpired()


def _unsigned(lease, role):
    return (
        LeaseSignature.objects.filter(lease=lease, role=role, signed_at__isnull=True)
        .order_by("-code_sent_at").first()
    )


def start_tenant_signing(deal, nida_raw, now=None):
    """Check the tenant's NIDA number and send a lease signing code to their login phone."""
    now = _now(now)
    tenant = deal.tenant
    if not (tenant.full_name or "").strip():
        raise NameRequired()
    _check_offer_open(deal, now)
    nida, verified = _verify_identity(nida_raw, tenant.full_name)
    with transaction.atomic():
        deal = _lock(deal)
        _check_offer_open(deal, now)
        lease = deal.lease
        LeaseSignature.objects.filter(
            lease=lease, role=LeaseSignature.Role.TENANT, signed_at__isnull=True
        ).delete()
        signature = LeaseSignature.objects.create(
            lease=lease, role=LeaseSignature.Role.TENANT, verified_name=verified, nida_number=nida,
            phone=tenant.phone, terms_hash=lease.terms_hash, code_sent_at=now,
        )
        lang = lang_or_default(tenant.preferred_language)
        otp.issue_code(
            tenant.phone, purpose=OTPCode.Purpose.LEASE, subject_id=lease.pk,
            message=messages.render("tenant_lease_code", lang, deal=deal),
        )
    return signature


def tenant_sign(deal, code, now=None):
    """Confirm the tenant's signature with the lease code. Freezes the offer's terms."""
    now = _now(now)
    _check_offer_open(deal, now)
    lease = deal.lease
    signature = _unsigned(lease, LeaseSignature.Role.TENANT)
    if signature is None:
        raise NotVerified()
    # Checked outside the transaction so wrong attempts are counted even though we raise.
    otp.check_code(signature.phone, code, OTPCode.Purpose.LEASE, subject_id=lease.pk)
    with transaction.atomic():
        deal = _lock(deal)
        _check_offer_open(deal, now)
        signature.signed_at = now
        signature.save(update_fields=["signed_at"])
        Lease.objects.filter(pk=lease.pk).update(status=Lease.Status.TENANT_SIGNED)
        deal.status = S.TENANT_SIGNED
        deal.save(update_fields=["status", "updated_at"])
    return deal


def start_landlord_signing(deal, nida_raw, staff, now=None):
    """Staff-assisted: check the landlord's NIDA and SMS a code to the landlord's own phone."""
    now = _now(now)
    if deal.status != S.PAID:
        raise InvalidState("The landlord signs after the tenant has signed and paid.")
    landlord = deal.listing.landlord
    nida, verified = _verify_identity(nida_raw, landlord.full_name)
    try:
        phone = normalize_tz_phone(landlord.phone)
    except _BadPhone as exc:
        raise DealActionRefused("The landlord's phone number on file is not valid.") from exc
    with transaction.atomic():
        deal = _lock(deal)
        if deal.status != S.PAID:
            raise InvalidState("The landlord signs after the tenant has signed and paid.")
        lease = deal.lease
        LeaseSignature.objects.filter(
            lease=lease, role=LeaseSignature.Role.LANDLORD, signed_at__isnull=True
        ).delete()
        signature = LeaseSignature.objects.create(
            lease=lease, role=LeaseSignature.Role.LANDLORD, verified_name=verified,
            nida_number=nida, phone=phone, terms_hash=lease.terms_hash, assisted_by=staff,
            code_sent_at=now,
        )
        otp.issue_code(
            phone, purpose=OTPCode.Purpose.LEASE, subject_id=lease.pk,
            message=messages.render("lease_code", lang_or_default(landlord.language), deal=deal),
        )
    return signature


def landlord_sign(deal, code, staff, now=None):
    """Staff enter the code the landlord read to them. Locks the lease and takes the room."""
    now = _now(now)
    if deal.status != S.PAID:
        raise InvalidState("The landlord signs after the tenant has signed and paid.")
    lease = deal.lease
    signature = _unsigned(lease, LeaseSignature.Role.LANDLORD)
    if signature is None:
        raise NotVerified("Check the landlord's NIDA number and send the code first.")
    otp.check_code(signature.phone, code, OTPCode.Purpose.LEASE, subject_id=lease.pk)
    with transaction.atomic():
        deal = _lock(deal)
        if deal.status != S.PAID:
            raise InvalidState("The landlord signs after the tenant has signed and paid.")
        signature.signed_at = now
        signature.assisted_by = staff
        signature.save(update_fields=["signed_at", "assisted_by"])
        Lease.objects.filter(pk=lease.pk).update(status=Lease.Status.SIGNED, locked_at=now)
        deal.status = S.SIGNED
        deal.signed_at = now
        deal.save(update_fields=["status", "signed_at", "updated_at"])
        _tell_tenant(deal, "lease_signed", K.LEASE_SIGNED)
        _tell_landlord(deal, "landlord_lease_signed", K.LEASE_SIGNED)
        _after_landlord_signed(deal, staff, now)
    return Deal.objects.get(pk=deal.pk)


# --- Payment (US1, research R2/R3/R8) -----------------------------------------------------------


def _close_pending(payment, reason, now):
    payment.status = PS.FAILED
    payment.error = f"{CLOSED_PREFIX}{reason}"[:300]
    payment.resolved_at = now
    payment.save(update_fields=["status", "error", "resolved_at"])


def _open_for_collect(deal, now):
    """Lock tenant + deal, check the deal can take a collect and close replaceable pending ones.

    A pending bank or lender collect on this deal can be replaced at once; a pending wallet
    collect only after ``REPLACEABLE_AFTER`` (the tenant may still be entering their PIN).
    """
    User.objects.select_for_update().get(pk=deal.tenant_id)
    deal = _lock(deal)
    if deal.status == S.OFFERED:
        raise NotSigned()
    if deal.status != S.TENANT_SIGNED:
        raise InvalidState()
    if deal.offer_expires_at and deal.offer_expires_at <= now:
        raise OfferExpired()
    pending = list(
        DealPayment.objects.select_for_update().filter(
            deal__tenant_id=deal.tenant_id, direction=D.COLLECT, status=PS.PENDING
        )
    )
    for p in pending:
        replaceable = p.deal_id == deal.pk and (
            p.method in (M.BANK, M.LENDER) or p.created_at <= now - REPLACEABLE_AFTER
        )
        if not replaceable:
            raise PaymentInProgress()
    for p in pending:
        _close_pending(p, "replaced by a new payment", now)
    return deal


def start_payment(deal, method, payer_phone="", now=None):
    """Collect the offer total. Wallets get a PIN prompt; bank transfer gets instructions."""
    now = _now(now)
    if method not in M.values or method == M.LENDER:
        raise InvalidProvider()
    phone = ""
    if method != M.BANK:
        try:
            phone = normalize_tz_phone(payer_phone or "")
        except _BadPhone as exc:
            raise InvalidPhone() from exc
    with transaction.atomic():
        deal = _open_for_collect(deal, now)
        if deal.total_tsh == 0:
            _mark_paid(deal, now)
            return deal
        payment = DealPayment.objects.create(
            deal=deal, direction=D.COLLECT, method=method, payer_phone=phone,
            amount_tsh=deal.total_tsh,
        )
        if method == M.BANK:
            payment.bank_reference = bank.make_reference(payment)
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
    return deal


def start_lender_funding(deal, lender_name, now=None):
    """The partner lender pays the offer total (Phase 7, R7). No phone and no gateway call: the
    lender is asked to fund by ``financing`` and confirms on the payment callback."""
    now = _now(now)
    with transaction.atomic():
        deal = _open_for_collect(deal, now)
        if deal.total_tsh == 0:
            raise DealActionRefused("Nothing to fund: the deal total is zero.")
        return DealPayment.objects.create(
            deal=deal, direction=D.COLLECT, method=M.LENDER, payer_name=(lender_name or "")[:80],
            amount_tsh=deal.total_tsh,
        )


def close_lender_collect(payment, reason, now=None):
    """Close a pending lender collect (the tenant withdrew). A late success is then refunded."""
    now = _now(now)
    with transaction.atomic():
        payment = DealPayment.objects.select_for_update().get(pk=payment.pk)
        if payment.method == M.LENDER and payment.direction == D.COLLECT and payment.status == PS.PENDING:
            _close_pending(payment, reason, now)
    return payment


def _mark_paid(deal, now, payment=None):
    settings_ = DealSettings.current()
    deal.status = S.PAID
    deal.paid_at = now
    deal.landlord_sign_by = now + timedelta(days=settings_.landlord_sign_days)
    deal.save(update_fields=["status", "paid_at", "landlord_sign_by", "updated_at"])
    RentCredit.objects.filter(deal=deal, used_at__isnull=True).update(used_at=now)
    _tell_tenant(deal, "payment_received", K.DEAL_PAID, amount_tsh=deal.total_tsh)
    _send_signal(signals.deal_paid, deal.pk, payment=payment.pk if payment else None)


def _send_signal(signal, deal_id, **kwargs):
    """Send a deals signal on commit with fresh rows; receivers must not break the deal flow."""

    def send():
        deal = Deal.objects.get(pk=deal_id)
        if "payment" in kwargs:
            pk = kwargs["payment"]
            extra = {"payment": DealPayment.objects.get(pk=pk) if pk else None}
        else:
            extra = kwargs
        for receiver, result in signal.send_robust(sender=Deal, deal=deal, **extra):
            if isinstance(result, Exception):
                logger.error("Deal signal receiver %s failed: %r", receiver, result, exc_info=result)

    transaction.on_commit(send)


def _refund(deal, collect, amount):
    """Refund ``amount`` to wherever ``collect`` came from (the lender's money to the lender).

    Bank and lender refunds stay pending until staff record them; wallets go to the gateway."""
    refund = DealPayment.objects.create(
        deal=deal, direction=D.REFUND, method=collect.method, payer_phone=collect.payer_phone,
        payer_name=collect.payer_name, bank_reference=collect.bank_reference, amount_tsh=amount,
    )
    if refund.method not in MANUAL_REFUND_METHODS:
        transaction.on_commit(lambda: _send_refund(refund.pk))
    return refund


def _send_refund(payment_id):
    payment = DealPayment.objects.get(pk=payment_id)
    try:
        ref = gateway.get_backend().refund(payment)
    except Exception as exc:  # provider down or refused: record it; staff retry
        logger.exception("Deal refund request failed for %s", payment.request_id)
        apply_result(payment.request_id, False, error=str(exc) or exc.__class__.__name__)
        return
    if ref:
        DealPayment.objects.filter(pk=payment.pk).update(provider_ref=str(ref)[:64])


def retry_refund(payment, staff):
    """A failed wallet refund: send the same amount again."""
    with transaction.atomic():
        payment = DealPayment.objects.select_for_update().get(pk=payment.pk)
        if payment.direction != D.REFUND or payment.status != PS.FAILED or payment.method in MANUAL_REFUND_METHODS:
            raise DealActionRefused("Only failed mobile-money refunds can be retried.")
        return _refund(payment.deal, payment, payment.amount_tsh)


def mark_refunded_manually(payment, staff, reference, now=None):
    """Bank and lender refunds: staff record the transfer they made, with its reference."""
    now = _now(now)
    reference = (reference or "").strip()
    if not reference:
        raise DealActionRefused("Enter the bank or lender reference of the refund.")
    with transaction.atomic():
        payment = DealPayment.objects.select_for_update().get(pk=payment.pk)
        if (
            payment.direction != D.REFUND or payment.method not in MANUAL_REFUND_METHODS
            or payment.status != PS.PENDING
        ):
            raise DealActionRefused("Only pending bank-transfer or lender refunds can be marked as refunded.")
        payment.status = PS.MANUAL
        payment.provider_ref = reference[:64]
        payment.resolved_at = now
        payment.error = f"Refunded manually by {staff}"[:300]
        payment.save(update_fields=["status", "provider_ref", "resolved_at", "error"])
    return payment


def apply_result(request_id, ok, *, provider_ref="", amount_tsh=None, error="", now=None):
    """Apply a provider outcome to a deal payment or payout attempt. Returns applied/duplicate."""
    now = _now(now)
    try:
        deal_id = DealPayment.objects.filter(request_id=request_id).values_list("deal_id", flat=True).first()
        payout_deal_id = None
        if deal_id is None:
            payout_deal_id = (
                PayoutAttempt.objects.filter(request_id=request_id)
                .values_list("payout__deal_id", flat=True).first()
            )
    except (ValidationError, ValueError) as exc:
        raise UnknownAttempt(str(request_id)) from exc
    if deal_id is not None:
        return _payment_result(deal_id, request_id, ok, provider_ref, amount_tsh, error, now)
    if payout_deal_id is not None:
        return _payout_result(payout_deal_id, request_id, ok, provider_ref, error, now)
    raise UnknownAttempt(str(request_id))


def _payment_result(deal_id, request_id, ok, provider_ref, amount_tsh, error, now):
    with transaction.atomic():
        deal = Deal.objects.select_for_update().get(pk=deal_id)
        payment = DealPayment.objects.select_for_update().get(request_id=request_id)
        late = False
        if payment.status != PS.PENDING:
            late = (
                ok and payment.direction == D.COLLECT and payment.status == PS.FAILED
                and payment.error.startswith(CLOSED_PREFIX)
            )
            if not late:
                payment.duplicate_results += 1
                payment.save(update_fields=["duplicate_results"])
                logger.info("Duplicate result for deal payment %s ignored", request_id)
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
        if late or deal.status != S.TENANT_SIGNED:
            # Paid after the offer closed or another attempt won: never keep the money.
            if received:
                _refund(deal, payment, received)
            return "applied"
        if received != payment.amount_tsh:
            payment.error = f"Amount mismatch: expected {payment.amount_tsh}, received {received}."
            payment.save(update_fields=["error"])
            if received:
                _refund(deal, payment, received)
            return "applied"
        _mark_paid(deal, now, payment)
    return "applied"


# --- Payout (US3, research R4) ------------------------------------------------------------------


def send_payout(deal, staff=None, now=None):
    """Request the landlord's rent x months. Without a payout account the deal waits for details."""
    now = _now(now)
    with transaction.atomic():
        deal = _lock(deal)
        if deal.status not in (S.SIGNED, S.CLOSED):
            raise DealActionRefused("Payouts are sent once both parties have signed.")
        if deal.payout_status not in (P.NOT_DUE, P.NEEDS_DETAILS, P.FAILED):
            raise DealActionRefused("This payout is already pending or paid.")
        account = LandlordPayoutAccount.objects.filter(landlord_id=deal.listing.landlord_id).first()
        if account is None:
            deal.payout_status = P.NEEDS_DETAILS
            deal.save(update_fields=["payout_status", "updated_at"])
            return None
        payout, _ = Payout.objects.get_or_create(
            deal=deal, defaults={"amount_tsh": deal.landlord_payout_tsh}
        )
        wallet = account.kind == LandlordPayoutAccount.Kind.WALLET
        attempt = PayoutAttempt.objects.create(
            payout=payout, amount_tsh=payout.amount_tsh, created_by=staff,
            destination_kind=account.kind,
            destination_provider=account.wallet_provider if wallet else "",
            destination_phone=account.wallet_phone if wallet else "",
            destination_bank="" if wallet else account.bank_name,
            destination_account_name="" if wallet else account.account_name,
            destination_account_number="" if wallet else account.account_number,
        )
        deal.payout_status = P.PENDING
        fields = ["payout_status", "updated_at"]
        if deal.status == S.SIGNED:
            deal.status = S.CLOSED
            deal.closed_at = now
            fields += ["status", "closed_at"]
        deal.save(update_fields=fields)
        transaction.on_commit(lambda: _send_payout(attempt.pk))
    return attempt


def _send_payout(attempt_id):
    attempt = PayoutAttempt.objects.get(pk=attempt_id)
    try:
        ref = payouts.get_backend().send(attempt)
    except Exception as exc:  # provider down: record the failure for staff to retry
        logger.exception("Payout request failed for %s", attempt.request_id)
        apply_result(attempt.request_id, False, error=str(exc) or exc.__class__.__name__)
        return
    if ref:
        PayoutAttempt.objects.filter(pk=attempt.pk).update(provider_ref=str(ref)[:64])


def retry_payout(deal, staff, now=None):
    if deal.payout_status != P.FAILED:
        raise DealActionRefused("Only failed payouts can be retried.")
    return send_payout(deal, staff, now)


def _payout_result(deal_id, request_id, ok, provider_ref, error, now):
    with transaction.atomic():
        deal = Deal.objects.select_for_update().get(pk=deal_id)
        attempt = PayoutAttempt.objects.select_for_update().get(request_id=request_id)
        if attempt.status != PayoutAttempt.Status.PENDING:
            attempt.duplicate_results += 1
            attempt.save(update_fields=["duplicate_results"])
            return "duplicate"
        attempt.status = PayoutAttempt.Status.SUCCEEDED if ok else PayoutAttempt.Status.FAILED
        attempt.resolved_at = now
        attempt.provider_ref = (provider_ref or attempt.provider_ref)[:64]
        attempt.error = "" if ok else (error or "")[:300]
        attempt.save()
        deal.payout_status = P.PAID_OUT if ok else P.FAILED
        deal.save(update_fields=["payout_status", "updated_at"])
        if ok:
            _tell_landlord(deal, "payout_sent", K.PAYOUT_SENT, amount_tsh=attempt.amount_tsh)
    return "applied"


# --- Closing (US4, research R11) ----------------------------------------------------------------


def _after_landlord_signed(deal, staff, now):
    """The room is taken: rent the listing, withdraw everyone else, then pay the landlord."""
    from viewings import services as viewing_services

    listing = Listing.objects.select_for_update().get(pk=deal.listing_id)
    if listing.status == Listing.Status.VERIFIED:
        listing.mark_rented()
    others = Deal.objects.filter(
        listing=listing, status__in=[S.REQUESTED, S.OFFERED, S.TENANT_SIGNED, S.PAID]
    ).exclude(pk=deal.pk).values_list("pk", flat=True)
    for pk in list(others):
        try:
            cancel_deal(
                Deal(pk=pk), staff, "Room taken", automatic=True, room_taken=True,
                expect=(S.REQUESTED, S.OFFERED, S.TENANT_SIGNED, S.PAID), now=now,
            )
        except DealActionRefused:
            continue
    bookings = ViewingBooking.objects.filter(
        listing=listing, starts_at__gte=now,
        status__in=[ViewingBooking.Status.CONFIRMED, ViewingBooking.Status.AWAITING_PAYMENT],
    )
    for booking in list(bookings):
        if booking.status == ViewingBooking.Status.CONFIRMED:
            viewing_services.cancel_by_staff(booking, staff, "Room taken", now=now)
        else:
            locked = ViewingBooking.objects.select_for_update().get(pk=booking.pk)
            if locked.status == ViewingBooking.Status.AWAITING_PAYMENT:
                viewing_services._expire(locked, now, notify=True)
    send_payout(deal, staff, now)


def cancel_deal(deal, staff, reason, *, automatic=False, room_taken=False, expect=None, now=None):
    """Cancel a deal: refund what was paid, release the credit, void the lease (FR-020, R11)."""
    now = _now(now)
    reason = (reason or "").strip()
    if not reason:
        raise DealActionRefused("Give a reason.")
    with transaction.atomic():
        deal = _lock(deal)
        if deal.status in (S.EXPIRED, S.CANCELLED):
            raise DealActionRefused("This deal is already finished.")
        if expect is not None and deal.status not in expect:
            raise DealActionRefused("The deal changed in the meantime.")
        if PayoutAttempt.objects.filter(
            payout__deal=deal,
            status__in=[PayoutAttempt.Status.PENDING, PayoutAttempt.Status.SUCCEEDED],
        ).exists():
            raise DealActionRefused("The landlord payout has been sent; handle this outside the app.")
        refund_tsh = None
        if deal.status in (S.PAID, S.SIGNED, S.CLOSED):
            collect = deal.payments.filter(direction=D.COLLECT, status=PS.SUCCEEDED).order_by("-resolved_at").first()
            if collect is not None and collect.received_amount_tsh:
                _refund(deal, collect, collect.received_amount_tsh)
                # Lender money goes back to the lender: the tenant is not told of a refund.
                if collect.method != M.LENDER:
                    refund_tsh = collect.received_amount_tsh
        for pending in deal.payments.select_for_update().filter(direction=D.COLLECT, status=PS.PENDING):
            _close_pending(pending, "deal cancelled", now)
        RentCredit.objects.filter(deal=deal).update(deal=None, used_at=None)
        _void_lease(deal, now)
        if deal.status in (S.SIGNED, S.CLOSED):
            Listing.objects.filter(pk=deal.listing_id, status=Listing.Status.RENTED).update(
                status=Listing.Status.VERIFIED
            )
        deal.status = S.CANCELLED
        deal.cancelled_at = now
        deal.cancelled_by = None if automatic else staff
        deal.cancel_reason = reason[:300]
        if deal.payout_status in (P.NEEDS_DETAILS, P.FAILED):
            deal.payout_status = P.NOT_DUE
        deal.save()
        if room_taken:
            _tell_tenant(deal, "room_taken", K.ROOM_TAKEN, refund_tsh=refund_tsh)
        else:
            _tell_tenant(deal, "deal_cancelled", K.DEAL_CANCELLED, reason=reason, refund_tsh=refund_tsh)
        _send_signal(signals.deal_ended, deal.pk, status=S.CANCELLED)
    return deal


def _void_lease(deal, now):
    lease = Lease.objects.filter(deal=deal).first()
    if lease is None:
        return
    lease.status = Lease.Status.VOID
    lease.voided_at = now
    lease.save(update_fields=["status", "voided_at"])
    OTPCode.objects.filter(
        purpose=OTPCode.Purpose.LEASE, subject_id=lease.pk, consumed_at__isnull=True
    ).update(consumed_at=now)


# --- Deadlines (research R8) --------------------------------------------------------------------


def process_deadlines(now=None):
    """Expire unpaid offers and cancel paid deals the landlord didn't sign in time. Idempotent."""
    now = _now(now)
    expired = 0
    stale = Deal.objects.filter(
        status__in=[S.OFFERED, S.TENANT_SIGNED], offer_expires_at__lte=now
    ).values_list("pk", flat=True)
    for pk in list(stale):
        with transaction.atomic():
            deal = Deal.objects.select_for_update().get(pk=pk)
            if deal.status not in (S.OFFERED, S.TENANT_SIGNED) or deal.offer_expires_at > now:
                continue
            for pending in deal.payments.select_for_update().filter(direction=D.COLLECT, status=PS.PENDING):
                _close_pending(pending, "offer expired", now)
            RentCredit.objects.filter(deal=deal, used_at__isnull=True).update(deal=None)
            _void_lease(deal, now)
            deal.status = S.EXPIRED
            deal.save(update_fields=["status", "updated_at"])
            _tell_tenant(deal, "offer_expired", K.DEAL_EXPIRED)
            _send_signal(signals.deal_ended, deal.pk, status=S.EXPIRED)
            expired += 1
    cancelled = 0
    overdue = Deal.objects.filter(status=S.PAID, landlord_sign_by__lte=now).values_list("pk", flat=True)
    for pk in list(overdue):
        try:
            cancel_deal(
                Deal(pk=pk), None, "Landlord did not sign in time", automatic=True,
                expect=(S.PAID,), now=now,
            )
            cancelled += 1
        except DealActionRefused:
            continue
    return expired, cancelled
