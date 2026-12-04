"""US1: free slots computed from visiting windows (research R1)."""
from datetime import time, timedelta

import pytest
from django.utils import timezone

from listings.models import Listing
from tests.conftest import local_at
from viewings import services
from viewings.models import BlockedDate, ViewingBooking, ViewingSettings

pytestmark = pytest.mark.django_db


def slot_starts(days):
    return [timezone.localtime(s) for _, slots in days for s, _ in slots]


def test_window_splits_into_30_minute_slots(make_listing, make_window):
    listing = make_listing()
    tomorrow = timezone.localdate() + timedelta(days=1)
    make_window(listing, tomorrow.weekday(), time(9), time(11))
    days = services.free_slots(listing, tomorrow, tomorrow)
    assert [s.strftime("%H:%M") for s in slot_starts(days)] == ["09:00", "09:30", "10:00", "10:30"]
    start, end = days[0][1][0]
    assert end - start == timedelta(minutes=30)


def test_partial_slot_at_window_end_is_dropped(make_listing, make_window):
    listing = make_listing()
    tomorrow = timezone.localdate() + timedelta(days=1)
    make_window(listing, tomorrow.weekday(), time(9), time(9, 45))
    assert [s.strftime("%H:%M") for s in slot_starts(services.free_slots(listing, tomorrow, tomorrow))] == ["09:00"]


def test_only_on_window_weekday(make_listing, make_window):
    listing = make_listing()
    tomorrow = timezone.localdate() + timedelta(days=1)
    make_window(listing, tomorrow.weekday())
    days = services.free_slots(listing)
    assert days and all(day.weekday() == tomorrow.weekday() for day, _ in days)


def test_blocked_date_has_no_slots(bookable_listing):
    tomorrow = timezone.localdate() + timedelta(days=1)
    BlockedDate.objects.create(listing=bookable_listing, date=tomorrow)
    days = dict(services.free_slots(bookable_listing))
    assert tomorrow not in days
    assert tomorrow + timedelta(days=1) in days


def test_min_notice_and_horizon(bookable_listing):
    now = local_at(1, 12)
    days = services.free_slots(bookable_listing, now=now)
    starts = slot_starts(days)
    assert min(starts) >= now + timedelta(minutes=120)
    assert max(d for d, _ in days) <= timezone.localdate(now) + timedelta(days=13)


def test_booked_slot_is_hidden(bookable_listing, named_tenant):
    start = local_at(2, 10)
    ViewingBooking.objects.create(
        tenant=named_tenant, listing=bookable_listing, starts_at=start, ends_at=start + timedelta(minutes=30)
    )
    assert start not in slot_starts(services.free_slots(bookable_listing))


def test_cancelled_booking_frees_slot(bookable_listing, named_tenant):
    start = local_at(2, 10)
    ViewingBooking.objects.create(
        tenant=named_tenant, listing=bookable_listing, starts_at=start,
        ends_at=start + timedelta(minutes=30), status=ViewingBooking.Status.CANCELLED_TENANT,
    )
    assert start in slot_starts(services.free_slots(bookable_listing))


def test_settings_change_slot_length(bookable_listing):
    settings = ViewingSettings.current()
    settings.slot_minutes = 60
    settings.save()
    tomorrow = timezone.localdate() + timedelta(days=1)
    starts = slot_starts(services.free_slots(bookable_listing, tomorrow, tomorrow))
    assert all(s.minute == 0 for s in starts)


def test_endpoint_shape(api_client, bookable_listing):
    tomorrow = timezone.localdate() + timedelta(days=1)
    res = api_client.get(
        f"/api/v1/listings/{bookable_listing.pk}/viewing-slots/",
        {"from": tomorrow.isoformat(), "to": tomorrow.isoformat()},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["slot_minutes"] == 30
    assert [d["date"] for d in body["days"]] == [tomorrow.isoformat()]
    first = body["days"][0]["slots"][0]
    assert first["starts_at"].startswith(f"{tomorrow.isoformat()}T08:00:00")
    assert first["starts_at"].endswith("+03:00")


def test_endpoint_no_windows_is_empty(api_client, make_listing):
    res = api_client.get(f"/api/v1/listings/{make_listing().pk}/viewing-slots/")
    assert res.status_code == 200
    assert res.json()["days"] == []


def test_endpoint_bad_range(api_client, bookable_listing):
    res = api_client.get(
        f"/api/v1/listings/{bookable_listing.pk}/viewing-slots/", {"from": "2030-01-05", "to": "2030-01-01"}
    )
    assert res.status_code == 400


@pytest.mark.parametrize("status", [Listing.Status.DRAFT, Listing.Status.RENTED])
def test_endpoint_hidden_for_unverified(api_client, make_listing, make_window, status):
    listing = make_listing(status=status)
    make_window(listing, 0)
    assert api_client.get(f"/api/v1/listings/{listing.pk}/viewing-slots/").status_code == 404
