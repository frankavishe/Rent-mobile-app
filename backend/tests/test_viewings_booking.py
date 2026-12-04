"""US1: booking rules and double-booking protection (research R2)."""
import threading
from datetime import timedelta

import pytest
from django.db import connection
from rest_framework.test import APIClient

from accounts.models import User
from listings.models import Listing
from tests.conftest import book_viewing, collect_attempt, local_at, settle
from viewings.models import ViewingBooking, ViewingSettings

pytestmark = pytest.mark.django_db

URL = "/api/v1/viewings/"


def book(client, listing, start):
    """Book and pay the deposit (Phase 4), so Phase 3 rules are tested on confirmed bookings."""
    res = book_viewing(client, listing, start)
    if res.status_code == 201:
        settle(collect_attempt(res.json()["id"]))
    return res


def make_named(phone, name="Tenant"):
    return User.objects.create_user(phone, full_name=name)


def test_books_a_free_slot(named_client, bookable_listing):
    start = local_at(1, 10)
    res = book(named_client, bookable_listing, start)
    assert res.status_code == 201, res.content
    body = res.json()
    assert body["status"] == "awaiting_payment"
    assert body["listing"]["id"] == bookable_listing.pk
    assert body["can_cancel"] is True
    booking = ViewingBooking.objects.get()
    assert booking.status == "confirmed"  # after the deposit was paid
    assert booking.starts_at == start
    assert booking.ends_at == start + timedelta(minutes=30)


def test_requires_login(api_client, bookable_listing):
    res = book(api_client, bookable_listing, local_at(1, 10))
    assert res.status_code == 401


def test_requires_name(tenant_client, bookable_listing):
    res = book(tenant_client, bookable_listing, local_at(1, 10))
    assert res.status_code == 400
    assert res.json()["code"] == "name_required"


@pytest.mark.parametrize("start", [
    lambda: local_at(1, 21),            # outside the 08:00–20:00 window
    lambda: local_at(1, 10, 10),        # not on a slot boundary
    lambda: local_at(30, 10),           # beyond the 14-day horizon
    lambda: local_at(-1, 10),           # in the past
])
def test_slot_unavailable(named_client, bookable_listing, start):
    res = book(named_client, bookable_listing, start())
    assert res.status_code == 400
    assert res.json()["code"] == "slot_unavailable"


def test_slot_taken(named_client, bookable_listing):
    start = local_at(1, 10)
    other = make_named("+255713000001")
    ViewingBooking.objects.create(
        tenant=other, listing=bookable_listing, starts_at=start, ends_at=start + timedelta(minutes=30)
    )
    res = book(named_client, bookable_listing, start)
    assert res.status_code == 409
    assert res.json()["code"] == "slot_taken"


def test_overlapping_booking_on_other_listing(named_client, bookable_listing, make_listing, make_window):
    from datetime import time

    second = make_listing(title="Studio")
    for weekday in range(7):
        make_window(second, weekday, time(8), time(20))
    start = local_at(1, 10)
    assert book(named_client, bookable_listing, start).status_code == 201
    res = book(named_client, second, start)
    assert res.status_code == 409
    assert res.json()["code"] == "overlapping_booking"


def test_one_upcoming_booking_per_listing(named_client, bookable_listing):
    assert book(named_client, bookable_listing, local_at(1, 10)).status_code == 201
    res = book(named_client, bookable_listing, local_at(2, 10))
    assert res.status_code == 409
    assert res.json()["code"] == "listing_already_booked"


def test_max_upcoming(named_client, make_listing, make_window):
    from datetime import time

    settings = ViewingSettings.current()
    settings.max_upcoming = 2
    settings.save()
    listings = []
    for i in range(3):
        listing = make_listing(title=f"Room {i}")
        for weekday in range(7):
            make_window(listing, weekday, time(8), time(20))
        listings.append(listing)
    assert book(named_client, listings[0], local_at(1, 9)).status_code == 201
    assert book(named_client, listings[1], local_at(1, 11)).status_code == 201
    res = book(named_client, listings[2], local_at(1, 13))
    assert res.status_code == 409
    assert res.json()["code"] == "too_many_bookings"


@pytest.mark.parametrize("status", [Listing.Status.DRAFT, Listing.Status.RENTED])
def test_unverified_listing_is_not_found(named_client, bookable_listing, status):
    bookable_listing.status = status
    bookable_listing.save()
    assert book(named_client, bookable_listing, local_at(1, 10)).status_code == 404


def test_missing_listing_is_not_found(named_client):
    res = named_client.post(URL, {"listing": 99999, "starts_at": local_at(1, 10).isoformat()}, format="json")
    assert res.status_code == 404


@pytest.mark.django_db(transaction=True)
def test_concurrent_attempts_one_wins(make_listing, make_window):
    from datetime import time

    listing = make_listing()
    for weekday in range(7):
        make_window(listing, weekday, time(8), time(20))
    tenants = [make_named(f"+2557130000{i:02d}", f"T{i}") for i in range(10)]
    start = local_at(1, 10)
    codes = []
    barrier = threading.Barrier(len(tenants))

    def attempt(user):
        client = APIClient()
        client.force_authenticate(user)
        barrier.wait()
        try:
            res = book(client, listing, start)
            codes.append((res.status_code, res.json().get("code")))
        finally:
            connection.close()

    threads = [threading.Thread(target=attempt, args=(t,)) for t in tenants]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sorted(c for c, _ in codes).count(201) == 1
    assert all(code == "slot_taken" for status, code in codes if status != 201)
    assert ViewingBooking.objects.filter(status="confirmed").count() == 1
