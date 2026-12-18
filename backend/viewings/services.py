"""Viewing workflow (Phases 3–4). Every booking status change and message goes through here.

Views and admin actions call these functions and never set statuses directly. Since Phase 4 a
booking starts ``awaiting_payment`` and holds its slot until the deposit is paid; the money side
of every booking event is delegated to ``deposits.services`` (research R4, R6).
"""
import logging
from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from deposits import gateway as deposit_gateway
from deposits import services as deposits
from deposits.models import Deposit, Provider

from accounts.phone import InvalidPhone, normalize_tz_phone
from listings.models import Listing

from . import messages, messaging
from .models import BlockedDate, NotificationLog, ViewingBooking, ViewingSettings, VisitingWindow

logger = logging.getLogger("dalali.viewings")

CONFIRMED = ViewingBooking.Status.CONFIRMED
AWAITING = ViewingBooking.Status.AWAITING_PAYMENT
EXPIRED = ViewingBooking.Status.EXPIRED


class BookingError(Exception):
    code = "invalid"
    detail = "This viewing cannot be booked."


class NameRequired(BookingError):
    code = "name_required"
    detail = "Add your full name before booking a viewing."


class SlotUnavailable(BookingError):
    code = "slot_unavailable"
    detail = "That time is not available for viewing."


class SlotTaken(BookingError):
    code = "slot_taken"
    detail = "Someone has just booked that time. Pick another slot."


class OverlappingBooking(BookingError):
    code = "overlapping_booking"
    detail = "You already have a viewing at that time."


class ListingAlreadyBooked(BookingError):
    code = "listing_already_booked"
    detail = "You already have an upcoming viewing for this room."


class TooManyBookings(BookingError):
    code = "too_many_bookings"
    detail = "You have reached the limit of upcoming viewings. Cancel one first."


class NotCancellable(BookingError):
    code = "not_cancellable"
    detail = "This viewing can no longer be cancelled."


class CancelCutoffPassed(BookingError):
    code = "cancel_cutoff_passed"
    detail = "It is too close to the viewing to cancel in the app. Please contact support."


class InvalidProvider(BookingError):
    code = "invalid_provider"
    detail = "Choose M-Pesa, Airtel Money or Mixx by Yas."


class InvalidPayerPhone(BookingError):
    code = "invalid_phone"
    detail = "Enter a valid Tanzanian mobile number to pay from."


class PaymentInProgress(BookingError):
    code = "payment_in_progress"
    detail = "Finish or cancel your other deposit payment first."


class PaymentUnavailable(BookingError):
    code = "payment_unavailable"
    detail = "The payment service is unavailable. Please try again shortly."


class BookingActionRefused(Exception):
    """Admin-side refusal (e.g. marking a future booking as no-show)."""


# --- Slots -------------------------------------------------------------------------------------


def _now(now):
    return now or timezone.now()


def live_q(now):
    """Bookings that occupy their slot: confirmed, or awaiting payment with the hold still on."""
    return Q(status=CONFIRMED) | Q(status=AWAITING, hold_expires_at__gt=now)


def bookable_range(now=None, settings_=None):
    """First and last local dates within the booking horizon."""
    s = settings_ or ViewingSettings.current()
    today = timezone.localdate(_now(now))
    return today, today + timedelta(days=s.horizon_days - 1)


def free_slots(listing, from_date=None, to_date=None, now=None):
    """Free slots per local date: ``[(date, [(starts_at, ends_at), ...]), ...]``.

    Only dates with at least one free slot are returned.
    """
    now = _now(now)
    s = ViewingSettings.current()
    first, last = bookable_range(now, s)
    from_date = max(from_date or first, first)
    to_date = min(to_date or last, last)
    if from_date > to_date:
        return []

    windows = list(VisitingWindow.objects.filter(listing=listing))
    if not windows:
        return []
    blocked = set(
        BlockedDate.objects.filter(listing=listing, date__range=(from_date, to_date))
        .values_list("date", flat=True)
    )
    tz = timezone.get_current_timezone()
    range_start = timezone.make_aware(datetime.combine(from_date, datetime.min.time()), tz)
    range_end = timezone.make_aware(
        datetime.combine(to_date + timedelta(days=1), datetime.min.time()), tz
    )
    taken = set(
        ViewingBooking.objects.filter(
            live_q(now), listing=listing, starts_at__gte=range_start, starts_at__lt=range_end
        ).values_list("starts_at", flat=True)
    )
    earliest = now + timedelta(minutes=s.min_notice_minutes)
    step = timedelta(minutes=s.slot_minutes)

    days = []
    day = from_date
    while day <= to_date:
        if day not in blocked:
            slots = []
            for window in sorted(
                (w for w in windows if w.weekday == day.weekday()), key=lambda w: w.start_time
            ):
                start = timezone.make_aware(datetime.combine(day, window.start_time), tz)
                end_of_window = timezone.make_aware(datetime.combine(day, window.end_time), tz)
                while start + step <= end_of_window:
                    if start >= earliest and start not in taken:
                        slots.append((start, start + step))
                    start += step
            if slots:
                days.append((day, slots))
        day += timedelta(days=1)
    return days


def is_free_slot(listing, starts_at, now=None):
    starts_at = starts_at.astimezone(timezone.get_current_timezone())
    day = starts_at.date()
    for _, slots in free_slots(listing, day, day, now):
        if any(start == starts_at for start, _ in slots):
            return True
    return False


# --- Booking -----------------------------------------------------------------------------------


def _upcoming(qs, now):
    return qs.filter(live_q(now), starts_at__gte=now)


def _expire(booking, now, *, notify):
    """awaiting_payment -> expired on a locked booking; the deposit becomes payment_failed."""
    booking.status = EXPIRED
    booking.hold_expires_at = None
    booking.save(update_fields=["status", "hold_expires_at", "updated_at"])
    deposit = Deposit.objects.select_for_update().filter(booking=booking).first()
    if deposit is not None:
        deposits.mark_payment_failed(deposit)
    if notify:
        booking_id = booking.pk
        transaction.on_commit(lambda: _notify_payment_failed(booking_id))


def expire_holds(now=None, *, queryset=None):
    """Expire every awaiting_payment booking whose hold has ended (research R5). Idempotent."""
    now = _now(now)
    qs = queryset if queryset is not None else ViewingBooking.objects.all()
    stale = list(
        qs.filter(status=AWAITING, hold_expires_at__lte=now).values_list("pk", flat=True)
    )
    expired = 0
    for pk in stale:
        with transaction.atomic():
            booking = ViewingBooking.objects.select_for_update().get(pk=pk)
            if booking.status == AWAITING and booking.hold_expires_at and booking.hold_expires_at <= now:
                _expire(booking, now, notify=True)
                expired += 1
    return expired


def create_booking(tenant, listing, starts_at, provider, payer_phone, now=None):
    """Hold ``starts_at`` on a verified ``listing`` and ask for the deposit (data-model.md).

    The booking is created ``awaiting_payment``; it is confirmed by ``payment_settled`` once the
    provider reports the payment. A gateway outage rolls everything back (research R4).
    """
    now = _now(now)
    if not Listing.verified.filter(pk=listing.pk).exists():
        raise Listing.DoesNotExist()
    if provider not in Provider.values:
        raise InvalidProvider()
    try:
        payer_phone = normalize_tz_phone(payer_phone)
    except InvalidPhone as exc:
        raise InvalidPayerPhone() from exc
    s = ViewingSettings.current()
    ends_at = starts_at + timedelta(minutes=s.slot_minutes)

    # Lapsed holds on this slot or of this tenant must not block a new booking (research R3).
    expire_holds(
        now,
        queryset=ViewingBooking.objects.filter(Q(listing=listing, starts_at=starts_at) | Q(tenant=tenant)),
    )

    with transaction.atomic():
        user_model = get_user_model()
        tenant = user_model.objects.select_for_update().get(pk=tenant.pk)
        if not tenant.full_name.strip():
            raise NameRequired()
        mine = ViewingBooking.objects.filter(tenant=tenant)
        if mine.filter(status=AWAITING, hold_expires_at__gt=now).exists():
            raise PaymentInProgress()
        if ViewingBooking.objects.filter(live_q(now), listing=listing, starts_at=starts_at).exists():
            raise SlotTaken()
        if not is_free_slot(listing, starts_at, now):
            raise SlotUnavailable()
        live_mine = mine.filter(live_q(now))
        if live_mine.filter(starts_at__lt=ends_at, ends_at__gt=starts_at).exists():
            raise OverlappingBooking()
        upcoming = _upcoming(mine, now)
        if upcoming.filter(listing=listing).exists():
            raise ListingAlreadyBooked()
        if upcoming.count() >= s.max_upcoming:
            raise TooManyBookings()
        from deposits.models import DepositSettings

        window = DepositSettings.current().payment_window_minutes
        try:
            with transaction.atomic():
                booking = ViewingBooking.objects.create(
                    tenant=tenant, listing=listing, starts_at=starts_at, ends_at=ends_at,
                    status=AWAITING, hold_expires_at=now + timedelta(minutes=window),
                )
        except IntegrityError as exc:
            raise SlotTaken() from exc
        try:
            with transaction.atomic():
                deposits.start_payment(booking, provider, payer_phone)
        except IntegrityError as exc:
            raise PaymentInProgress() from exc
        except (deposit_gateway.GatewayUnavailable, deposit_gateway.GatewayRejected) as exc:
            logger.warning("Deposit collect failed for tenant %s: %s", tenant.pk, exc)
            raise PaymentUnavailable() from exc
    return booking


def payment_settled(booking, ok, now=None):
    """Called by ``deposits.services.apply_result``. Returns True if the booking was confirmed."""
    now = _now(now)
    booking = ViewingBooking.objects.select_for_update().get(pk=booking.pk)
    if booking.status != AWAITING:
        return False
    if not ok:
        _expire(booking, now, notify=True)
        return False
    booking.status = CONFIRMED
    booking.hold_expires_at = None
    booking.save(update_fields=["status", "hold_expires_at", "updated_at"])
    booking_id = booking.pk
    transaction.on_commit(lambda: _notify_booked(booking_id))
    return True


def _notify_booked(booking_id):
    booking = _load(booking_id)
    tenant = booking.tenant
    role, phone, channel, lang = recipient(booking.listing)
    _deliver(
        booking, NotificationLog.Kind.ALERT, role, phone, channel, lang,
        messages.render("alert", lang, booking=booking, tenant_name=tenant.full_name),
    )
    tenant_lang = messages.lang_or_default(tenant.preferred_language)
    deposit = Deposit.objects.filter(booking=booking).first()
    _deliver(
        booking, NotificationLog.Kind.CONFIRMATION, NotificationLog.Role.TENANT, tenant.phone,
        messaging.SMS, tenant_lang,
        messages.render(
            "confirmation", tenant_lang, booking=booking,
            amount_tsh=deposit.amount_tsh if deposit else None,
        ),
    )


def _notify_payment_failed(booking_id):
    booking = _load(booking_id)
    lang = messages.lang_or_default(booking.tenant.preferred_language)
    _deliver(
        booking, NotificationLog.Kind.PAYMENT_FAILED, NotificationLog.Role.TENANT,
        booking.tenant.phone, messaging.SMS, lang,
        messages.render("payment_failed", lang, booking=booking),
    )


# --- Notifications -----------------------------------------------------------------------------


def _load(booking_id):
    return ViewingBooking.objects.select_related(
        "tenant", "listing", "listing__landlord", "listing__neighborhood"
    ).get(pk=booking_id)


def recipient(listing):
    """Who opens the door: the caretaker when one is recorded, else the landlord."""
    landlord = listing.landlord
    if landlord.caretaker_phone.strip():
        return (
            NotificationLog.Role.CARETAKER, landlord.caretaker_phone,
            landlord.caretaker_channel, landlord.caretaker_language,
        )
    return NotificationLog.Role.LANDLORD, landlord.phone, landlord.channel, landlord.language


def _deliver(booking, kind, role, phone, channel, lang, body, subject=""):
    """Send one message and log the attempt. Never raises: a failed send never undoes a booking.

    ``booking`` may be None for messages that are not about a viewing (Phase 7 add-ons); then
    ``subject`` (e.g. ``bill:12``) says what the message is about.
    """
    log = NotificationLog(
        booking=booking, kind=kind, recipient_role=role, channel=channel,
        phone=(phone or "")[:16], language=lang, body=body, subject=subject[:32],
    )
    try:
        log.phone = normalize_tz_phone(phone)
        messaging.send(channel, log.phone, body)
        log.ok = True
    except InvalidPhone:
        log.error = "Invalid or missing phone number."
    except Exception as exc:  # provider failure: record it for staff to resend
        logger.exception("Message failed (booking %s, %s)", getattr(booking, "pk", None), subject)
        log.error = str(exc)[:300] or exc.__class__.__name__
    log.save()
    return log


def resend(log):
    """Send a logged message again; creates a new log entry."""
    return _deliver(
        log.booking, log.kind, log.recipient_role, log.phone, log.channel, log.language, log.body,
        subject=log.subject,
    )


def _notify_cancelled(booking_id, *, tell_tenant):
    booking = _load(booking_id)
    role, phone, channel, lang = recipient(booking.listing)
    _deliver(
        booking, NotificationLog.Kind.CANCELLATION, role, phone, channel, lang,
        messages.render("cancellation", lang, booking=booking),
    )
    if tell_tenant:
        tenant_lang = messages.lang_or_default(booking.tenant.preferred_language)
        _deliver(
            booking, NotificationLog.Kind.CANCELLATION, NotificationLog.Role.TENANT,
            booking.tenant.phone, messaging.SMS, tenant_lang,
            messages.render("cancellation", tenant_lang, booking=booking),
        )


# --- Tenant self-service -----------------------------------------------------------------------


def can_cancel(booking, now=None):
    if booking.status == AWAITING:
        return True
    s = ViewingSettings.current()
    return booking.status == CONFIRMED and _now(now) <= booking.starts_at - timedelta(
        minutes=s.cancel_cutoff_minutes
    )


def _deposit_of(booking):
    """The booking's deposit, or None for bookings made before Phase 4."""
    return Deposit.objects.filter(booking=booking).first()


def is_location_revealed(booking, now=None):
    """Clarification 2026-12-04: the exact pin only on the viewing day, while confirmed."""
    return booking.status == CONFIRMED and timezone.localdate(booking.starts_at) == timezone.localdate(
        _now(now)
    )


def cancel_by_tenant(booking, now=None):
    now = _now(now)
    with transaction.atomic():
        booking = ViewingBooking.objects.select_for_update().get(pk=booking.pk)
        if booking.status == AWAITING:
            # Not paid yet: release the hold, nothing to refund (a late payment is refunded).
            _expire(booking, now, notify=False)
            return booking
        if booking.status != CONFIRMED:
            raise NotCancellable()
        if not can_cancel(booking, now):
            raise CancelCutoffPassed()
        booking.status = ViewingBooking.Status.CANCELLED_TENANT
        booking.cancelled_at = now
        booking.cancelled_by_id = booking.tenant_id
        booking.save(update_fields=["status", "cancelled_at", "cancelled_by", "updated_at"])
        deposit = _deposit_of(booking)
        if deposit is not None and deposit.status == Deposit.Status.HELD:
            deposits.refund(deposit)
        transaction.on_commit(lambda: _notify_cancelled(booking.pk, tell_tenant=False))
    return booking


def send_due_reminders(now=None):
    """Send one reminder per confirmed booking that starts within the reminder lead time."""
    now = _now(now)
    s = ViewingSettings.current()
    due = ViewingBooking.objects.filter(
        status=CONFIRMED,
        reminder_sent_at__isnull=True,
        starts_at__gt=now,
        starts_at__lte=now + timedelta(minutes=s.reminder_lead_minutes),
    ).values_list("pk", flat=True)
    sent = 0
    for pk in list(due):
        claimed = ViewingBooking.objects.filter(
            pk=pk, status=CONFIRMED, reminder_sent_at__isnull=True
        ).update(reminder_sent_at=now)
        if not claimed:
            continue
        booking = _load(pk)
        lang = messages.lang_or_default(booking.tenant.preferred_language)
        link = ""
        if is_location_revealed(booking, now):
            point = booking.listing.location
            link = messages.map_url(point.y, point.x)
        _deliver(
            booking, NotificationLog.Kind.REMINDER, NotificationLog.Role.TENANT, booking.tenant.phone,
            messaging.SMS, lang, messages.render("reminder", lang, booking=booking, map_link=link),
        )
        sent += 1
    return sent


# --- Staff -------------------------------------------------------------------------------------


def cancel_by_staff(booking, staff, reason, now=None):
    now = _now(now)
    with transaction.atomic():
        booking = ViewingBooking.objects.select_for_update().get(pk=booking.pk)
        if booking.status != CONFIRMED:
            raise BookingActionRefused("Only confirmed viewings can be cancelled.")
        booking.status = ViewingBooking.Status.CANCELLED_STAFF
        booking.cancelled_at = now
        booking.cancelled_by = staff
        booking.cancel_reason = reason[:300]
        booking.save(
            update_fields=["status", "cancelled_at", "cancelled_by", "cancel_reason", "updated_at"]
        )
        deposit = _deposit_of(booking)
        if deposit is not None and deposit.status == Deposit.Status.HELD:
            deposits.refund(deposit, by=staff)
        transaction.on_commit(lambda: _notify_cancelled(booking.pk, tell_tenant=True))
    return booking


def _mark(booking, staff, status, now, settle=None):
    """Mark a past confirmed booking; ``settle(deposit)`` applies the deposit outcome (R6)."""
    now = _now(now)
    with transaction.atomic():
        booking = ViewingBooking.objects.select_for_update().get(pk=booking.pk)
        if booking.status != CONFIRMED:
            raise BookingActionRefused("Only confirmed viewings can be marked.")
        if booking.starts_at > now:
            raise BookingActionRefused("This viewing has not started yet.")
        booking.status = status
        booking.marked_at = now
        booking.marked_by = staff
        booking.save(update_fields=["status", "marked_at", "marked_by", "updated_at"])
        deposit = _deposit_of(booking)
        if deposit is not None and settle is not None:
            try:
                settle(deposit)
            except deposits.DepositActionRefused as exc:
                raise BookingActionRefused(str(exc)) from exc
    return booking


def mark_attended(booking, staff, now=None, *, taking_room=False):
    """Attended: refund the deposit, or credit it to rent when the tenant takes the room."""
    if taking_room:
        settle = lambda d: deposits.credit(d, by=staff, now=now)  # noqa: E731
    else:
        settle = lambda d: deposits.refund(d, by=staff)  # noqa: E731
    return _mark(booking, staff, ViewingBooking.Status.ATTENDED, now, settle)


def mark_no_show(booking, staff, now=None):
    """No-show: the deposit is forfeited (clarification 2026-12-04)."""
    return _mark(
        booking, staff, ViewingBooking.Status.NO_SHOW, now,
        lambda d: deposits.forfeit(d, by=staff, now=now),
    )


def upcoming_for_listing(listing, dates=None, now=None):
    """Confirmed future bookings of a listing (optionally only on the given local dates)."""
    qs = _upcoming(ViewingBooking.objects.filter(listing=listing), _now(now)).select_related("tenant")
    bookings = list(qs.order_by("starts_at"))
    if dates is not None:
        dates = set(dates)
        bookings = [b for b in bookings if timezone.localdate(b.starts_at) in dates]
    return bookings


# --- Visiting windows (Phase 8, R4b: shared by the admin inline and the staff API) ------------

WINDOW_OVERLAP = "Visiting windows on the same day must not overlap."


def validate_windows(windows):
    """`windows` is an iterable of (weekday, start_time, end_time). Raises ValidationError."""
    seen = []
    for weekday, start, end in windows:
        if start is None or end is None or weekday is None:
            continue
        if start >= end:
            raise ValidationError("The window must end after it starts.")
        for other_day, other_start, other_end in seen:
            if other_day == weekday and start < other_end and other_start < end:
                raise ValidationError(WINDOW_OVERLAP)
        seen.append((weekday, start, end))


def replace_windows(listing, windows, staff=None):
    """Validate, then replace all of a listing's visiting windows in one transaction."""
    windows = [(w["weekday"], w["start_time"], w["end_time"]) for w in windows]
    validate_windows(windows)
    with transaction.atomic():
        VisitingWindow.objects.filter(listing=listing).delete()
        VisitingWindow.objects.bulk_create([
            VisitingWindow(listing=listing, weekday=d, start_time=s, end_time=e)
            for d, s, e in windows
        ])
    return list(listing.visiting_windows.all())


def replace_blocked_dates(listing, dates, staff=None):
    """Replace a listing's blocked dates; returns the upcoming bookings on those dates."""
    with transaction.atomic():
        BlockedDate.objects.filter(listing=listing).delete()
        BlockedDate.objects.bulk_create([
            BlockedDate(listing=listing, date=d["date"], note=d.get("note", "") or "")
            for d in dates
        ])
    return upcoming_for_listing(listing, [d["date"] for d in dates])
