"""US4: staff tools in the Django admin."""
from datetime import time, timedelta

import pytest
from django.contrib import admin as django_admin
from django.contrib.messages import get_messages
from django.contrib.messages.storage.fallback import FallbackStorage
from django.forms import inlineformset_factory
from django.test import RequestFactory
from django.utils import timezone

from accounts.sms import LocmemSmsBackend
from listings.models import Listing
from tests.conftest import local_at
from viewings import services
from viewings.inlines import BlockedDateInline, VisitingWindowFormSet
from viewings.models import BlockedDate, NotificationLog, ViewingBooking, VisitingWindow

pytestmark = pytest.mark.django_db

BOOKINGS = "/admin/viewings/viewingbooking/"
LOGS = "/admin/viewings/notificationlog/"
LISTINGS = "/admin/listings/listing/"


@pytest.fixture
def staff_client(client, staff):
    client.force_login(staff)
    return client


def run_action(client, url, action, objs, **extra):
    return client.post(url, {"action": action, "_selected_action": [o.pk for o in objs], **extra}, follow=True)


def make_booking(tenant, listing, start, status=ViewingBooking.Status.CONFIRMED):
    return ViewingBooking.objects.create(
        tenant=tenant, listing=listing, starts_at=start, ends_at=start + timedelta(minutes=30), status=status
    )


@pytest.mark.parametrize("url", [
    BOOKINGS, LOGS, "/admin/viewings/viewingsettings/", "/admin/listings/landlord/",
])
def test_pages_render(staff_client, named_tenant, bookable_listing, url):
    make_booking(named_tenant, bookable_listing, local_at(1, 10))
    res = staff_client.get(url, follow=True)
    assert res.status_code == 200


def test_listing_change_page_has_viewing_inlines(staff_client, bookable_listing, landlord):
    page = staff_client.get(f"{LISTINGS}{bookable_listing.pk}/change/").content.decode()
    assert "Visiting windows" in page and "Blocked dates" in page
    page = staff_client.get(f"/admin/listings/landlord/{landlord.pk}/change/").content.decode()
    assert "caretaker_channel" in page and "caretaker_language" in page


def test_booking_change_page(staff_client, named_tenant, bookable_listing):
    booking = make_booking(named_tenant, bookable_listing, local_at(1, 10))
    assert staff_client.get(f"{BOOKINGS}{booking.pk}/change/").status_code == 200


def test_staff_cancel_with_reason_notifies_both(staff_client, staff, named_tenant, bookable_listing, landlord, django_capture_on_commit_callbacks):
    booking = make_booking(named_tenant, bookable_listing, local_at(1, 10))
    prompt = staff_client.post(BOOKINGS, {"action": "action_cancel", "_selected_action": [booking.pk]})
    assert "Cancel viewings" in prompt.content.decode()
    with django_capture_on_commit_callbacks(execute=True):
        run_action(staff_client, BOOKINGS, "action_cancel", [booking], apply="1", reason="Landlord away")
    booking.refresh_from_db()
    assert booking.status == ViewingBooking.Status.CANCELLED_STAFF
    assert booking.cancel_reason == "Landlord away" and booking.cancelled_by == staff
    assert {p for p, _ in LocmemSmsBackend.outbox} == {landlord.phone, named_tenant.phone}


def test_mark_no_show_past_only(staff_client, staff, named_tenant, bookable_listing, make_listing):
    past = make_booking(named_tenant, bookable_listing, local_at(-1, 10))
    future = make_booking(named_tenant, make_listing(title="B"), local_at(1, 10))
    res = run_action(staff_client, BOOKINGS, "action_mark_no_show", [past, future])
    past.refresh_from_db()
    future.refresh_from_db()
    assert past.status == ViewingBooking.Status.NO_SHOW and past.marked_by == staff
    assert future.status == ViewingBooking.Status.CONFIRMED
    assert "has not started yet" in res.content.decode()


def test_mark_attended(staff_client, named_tenant, bookable_listing):
    past = make_booking(named_tenant, bookable_listing, local_at(-1, 10))
    run_action(staff_client, BOOKINGS, "action_mark_attended", [past])
    past.refresh_from_db()
    assert past.status == ViewingBooking.Status.ATTENDED


def test_resend_action(staff_client, named_tenant, bookable_listing, landlord):
    booking = make_booking(named_tenant, bookable_listing, local_at(1, 10))
    log = NotificationLog.objects.create(
        booking=booking, kind="alert", recipient_role="landlord", channel="sms",
        phone=landlord.phone, language="sw", body="Hello", ok=False, error="boom",
    )
    res = run_action(staff_client, LOGS, "action_resend", [log])
    assert "1 message(s) resent" in res.content.decode()
    assert LocmemSmsBackend.outbox == [(landlord.phone, "Hello")]
    assert NotificationLog.objects.filter(ok=True).count() == 1


def test_mark_rented_warns_about_upcoming(staff_client, named_tenant, bookable_listing):
    make_booking(named_tenant, bookable_listing, local_at(1, 10))
    res = run_action(staff_client, LISTINGS, "action_mark_rented", [bookable_listing])
    bookable_listing.refresh_from_db()
    assert bookable_listing.status == Listing.Status.RENTED
    assert "still has 1 upcoming viewing" in res.content.decode()
    assert ViewingBooking.objects.get().status == ViewingBooking.Status.CONFIRMED


def test_blocked_date_save_warns(staff, named_tenant, bookable_listing):
    start = local_at(2, 10)
    make_booking(named_tenant, bookable_listing, start)
    BlockedDate.objects.create(listing=bookable_listing, date=timezone.localdate(start))
    model_admin = django_admin.site._registry[Listing]
    request = RequestFactory().post("/")
    request.user = staff
    request.session = {}
    request._messages = FallbackStorage(request)
    formset = inlineformset_factory(Listing, BlockedDate, fields=["date", "note"], extra=0)(
        instance=bookable_listing, data={"blocked_dates-TOTAL_FORMS": "0", "blocked_dates-INITIAL_FORMS": "0"}
    )
    assert formset.is_valid()
    model_admin.save_formset(request, None, formset, True)
    texts = [str(m) for m in get_messages(request)]
    assert any("still has 1 upcoming viewing" in t for t in texts)
    assert BlockedDateInline.model is BlockedDate


def _window_formset(listing, rows):
    factory = inlineformset_factory(
        Listing, VisitingWindow, formset=VisitingWindowFormSet,
        fields=["weekday", "start_time", "end_time"], extra=0,
    )
    data = {"visiting_windows-TOTAL_FORMS": str(len(rows)), "visiting_windows-INITIAL_FORMS": "0"}
    for i, (day, start, end) in enumerate(rows):
        data.update({
            f"visiting_windows-{i}-weekday": str(day),
            f"visiting_windows-{i}-start_time": start,
            f"visiting_windows-{i}-end_time": end,
        })
    return factory(instance=listing, data=data)


def test_window_validation(make_listing):
    listing = make_listing()
    assert _window_formset(listing, [(0, "09:00", "12:00"), (0, "15:00", "18:00")]).is_valid()
    assert not _window_formset(listing, [(0, "09:00", "12:00"), (0, "11:00", "13:00")]).is_valid()
    assert not _window_formset(listing, [(1, "12:00", "09:00")]).is_valid()


def test_upcoming_for_listing_filters_dates(named_tenant, bookable_listing):
    b = make_booking(named_tenant, bookable_listing, local_at(2, 10))
    assert services.upcoming_for_listing(bookable_listing) == [b]
    assert services.upcoming_for_listing(bookable_listing, [timezone.localdate()]) == []
    assert time(10) == timezone.localtime(b.starts_at).time()
