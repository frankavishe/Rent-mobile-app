"""Viewing workflow (Phase 3). Every status change and message goes through here.

Views and admin actions call these functions and never set statuses directly.
"""
import logging
from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts.phone import InvalidPhone, normalize_tz_phone
from listings.models import Listing

from . import messages, messaging
from .models import BlockedDate, NotificationLog, ViewingBooking, ViewingSettings, VisitingWindow

logger = logging.getLogger("dalali.viewings")

CONFIRMED = ViewingBooking.Status.CONFIRMED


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


class BookingActionRefused(Exception):
    """Admin-side refusal (e.g. marking a future booking as no-show)."""


# --- Slots -------------------------------------------------------------------------------------


def _now(now):
    return now or timezone.now()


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
            listing=listing, status=CONFIRMED, starts_at__gte=range_start, starts_at__lt=range_end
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
    return qs.filter(status=CONFIRMED, starts_at__gte=now)


def create_booking(tenant, listing, starts_at, now=None):
    """Book ``starts_at`` on a verified ``listing`` for ``tenant`` (data-model.md rules)."""
    now = _now(now)
    if not Listing.verified.filter(pk=listing.pk).exists():
        raise Listing.DoesNotExist()
    s = ViewingSettings.current()
    ends_at = starts_at + timedelta(minutes=s.slot_minutes)

    with transaction.atomic():
        user_model = get_user_model()
        tenant = user_model.objects.select_for_update().get(pk=tenant.pk)
        if not tenant.full_name.strip():
            raise NameRequired()
        if ViewingBooking.objects.filter(listing=listing, starts_at=starts_at, status=CONFIRMED).exists():
            raise SlotTaken()
        if not is_free_slot(listing, starts_at, now):
            raise SlotUnavailable()
        mine = ViewingBooking.objects.filter(tenant=tenant, status=CONFIRMED)
        if mine.filter(starts_at__lt=ends_at, ends_at__gt=starts_at).exists():
            raise OverlappingBooking()
        upcoming = _upcoming(mine, now)
        if upcoming.filter(listing=listing).exists():
            raise ListingAlreadyBooked()
        if upcoming.count() >= s.max_upcoming:
            raise TooManyBookings()
        try:
            with transaction.atomic():
                booking = ViewingBooking.objects.create(
                    tenant=tenant, listing=listing, starts_at=starts_at, ends_at=ends_at
                )
        except IntegrityError as exc:
            raise SlotTaken() from exc
        transaction.on_commit(lambda: _notify_booked(booking.pk))
    return booking


def _notify_booked(booking_id):
    booking = _load(booking_id)
    tenant = booking.tenant
    role, phone, channel, lang = recipient(booking.listing)
    _deliver(
        booking, NotificationLog.Kind.ALERT, role, phone, channel, lang,
        messages.render("alert", lang, booking=booking, tenant_name=tenant.full_name),
    )
    tenant_lang = messages.lang_or_default(tenant.preferred_language)
    _deliver(
        booking, NotificationLog.Kind.CONFIRMATION, NotificationLog.Role.TENANT, tenant.phone,
        messaging.SMS, tenant_lang, messages.render("confirmation", tenant_lang, booking=booking),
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


def _deliver(booking, kind, role, phone, channel, lang, body):
    """Send one message and log the attempt. Never raises: a failed send never undoes a booking."""
    log = NotificationLog(
        booking=booking, kind=kind, recipient_role=role, channel=channel,
        phone=(phone or "")[:16], language=lang, body=body,
    )
    try:
        log.phone = normalize_tz_phone(phone)
        messaging.send(channel, log.phone, body)
        log.ok = True
    except InvalidPhone:
        log.error = "Invalid or missing phone number."
    except Exception as exc:  # provider failure: record it for staff to resend
        logger.exception("Viewing message failed for booking %s", booking.pk)
        log.error = str(exc)[:300] or exc.__class__.__name__
    log.save()
    return log


def resend(log):
    """Send a logged message again; creates a new log entry."""
    return _deliver(
        log.booking, log.kind, log.recipient_role, log.phone, log.channel, log.language, log.body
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
    s = ViewingSettings.current()
    return booking.status == CONFIRMED and _now(now) <= booking.starts_at - timedelta(
        minutes=s.cancel_cutoff_minutes
    )


def is_location_revealed(booking, now=None):
    """Clarification 2026-12-04: the exact pin only on the viewing day, while confirmed."""
    return booking.status == CONFIRMED and timezone.localdate(booking.starts_at) == timezone.localdate(
        _now(now)
    )


def cancel_by_tenant(booking, now=None):
    now = _now(now)
    with transaction.atomic():
        booking = ViewingBooking.objects.select_for_update().get(pk=booking.pk)
        if booking.status != CONFIRMED:
            raise NotCancellable()
        if not can_cancel(booking, now):
            raise CancelCutoffPassed()
        booking.status = ViewingBooking.Status.CANCELLED_TENANT
        booking.cancelled_at = now
        booking.cancelled_by_id = booking.tenant_id
        booking.save(update_fields=["status", "cancelled_at", "cancelled_by", "updated_at"])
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
        transaction.on_commit(lambda: _notify_cancelled(booking.pk, tell_tenant=True))
    return booking


def _mark(booking, staff, status, now):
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
    return booking


def mark_attended(booking, staff, now=None):
    return _mark(booking, staff, ViewingBooking.Status.ATTENDED, now)


def mark_no_show(booking, staff, now=None):
    return _mark(booking, staff, ViewingBooking.Status.NO_SHOW, now)


def upcoming_for_listing(listing, dates=None, now=None):
    """Confirmed future bookings of a listing (optionally only on the given local dates)."""
    qs = _upcoming(ViewingBooking.objects.filter(listing=listing), _now(now)).select_related("tenant")
    bookings = list(qs.order_by("starts_at"))
    if dates is not None:
        dates = set(dates)
        bookings = [b for b in bookings if timezone.localdate(b.starts_at) in dates]
    return bookings
