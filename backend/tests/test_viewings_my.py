"""US3: My viewings list, detail (exact pin on the viewing day), tenant cancellation."""
from datetime import timedelta

import pytest
from django.utils import timezone

from accounts.models import User
from accounts.sms import LocmemSmsBackend
from tests.conftest import local_at
from viewings.models import NotificationLog, ViewingBooking

pytestmark = pytest.mark.django_db

EXACT = ("6.776543", "39.224987")


def make_booking(tenant, listing, start, status=ViewingBooking.Status.CONFIRMED):
    return ViewingBooking.objects.create(
        tenant=tenant, listing=listing, starts_at=start, ends_at=start + timedelta(minutes=30), status=status
    )


def test_upcoming_and_past(named_client, named_tenant, bookable_listing, make_listing):
    other = make_listing(title="Other")
    later = make_booking(named_tenant, bookable_listing, local_at(3, 10))
    sooner = make_booking(named_tenant, other, local_at(1, 10))
    cancelled = make_booking(named_tenant, other, local_at(2, 10), ViewingBooking.Status.CANCELLED_TENANT)
    old = make_booking(named_tenant, other, local_at(-3, 10), ViewingBooking.Status.ATTENDED)

    upcoming = named_client.get("/api/v1/me/viewings/").json()["results"]
    assert [v["id"] for v in upcoming] == [sooner.pk, later.pk]
    past = named_client.get("/api/v1/me/viewings/", {"scope": "past"}).json()["results"]
    assert [v["id"] for v in past] == [cancelled.pk, old.pk]
    assert all(v["exact_lat"] is None and v["location_revealed"] is False for v in upcoming + past)


def test_only_own_bookings(named_client, bookable_listing):
    stranger = User.objects.create_user("+255713999999", full_name="Other")
    booking = make_booking(stranger, bookable_listing, local_at(1, 10))
    assert named_client.get("/api/v1/me/viewings/").json()["count"] == 0
    assert named_client.get(f"/api/v1/me/viewings/{booking.pk}/").status_code == 404
    assert named_client.post(f"/api/v1/me/viewings/{booking.pk}/cancel/").status_code == 404


def test_requires_login(api_client):
    assert api_client.get("/api/v1/me/viewings/").status_code == 401


def test_exact_pin_only_on_viewing_day(named_client, named_tenant, bookable_listing, make_listing):
    today = make_booking(named_tenant, bookable_listing, timezone.now())
    body = named_client.get(f"/api/v1/me/viewings/{today.pk}/").json()
    assert body["location_revealed"] is True
    assert body["exact_lat"] == pytest.approx(-6.776543)
    assert body["exact_lng"] == pytest.approx(39.224987)

    tomorrow = make_booking(named_tenant, make_listing(title="B"), local_at(1, 10))
    body = named_client.get(f"/api/v1/me/viewings/{tomorrow.pk}/").json()
    assert body["location_revealed"] is False and body["exact_lat"] is None
    assert EXACT[0] not in str(body)


def test_cancelled_today_hides_pin(named_client, named_tenant, bookable_listing):
    booking = make_booking(named_tenant, bookable_listing, timezone.now(), ViewingBooking.Status.CANCELLED_TENANT)
    body = named_client.get(f"/api/v1/me/viewings/{booking.pk}/").json()
    assert body["location_revealed"] is False and body["exact_lat"] is None


def test_cancel(named_client, named_tenant, bookable_listing, landlord, django_capture_on_commit_callbacks):
    start = local_at(2, 10)
    booking = make_booking(named_tenant, bookable_listing, start)
    with django_capture_on_commit_callbacks(execute=True):
        res = named_client.post(f"/api/v1/me/viewings/{booking.pk}/cancel/")
    assert res.status_code == 200
    assert res.json()["status"] == "cancelled_tenant"
    booking.refresh_from_db()
    assert booking.cancelled_by == named_tenant and booking.cancelled_at
    # Landlord told; tenant not messaged for their own cancellation.
    assert [p for p, _ in LocmemSmsBackend.outbox] == [landlord.phone]
    assert NotificationLog.objects.get().kind == "cancellation"
    # Slot is free again.
    slots = named_client.get(
        f"/api/v1/listings/{bookable_listing.pk}/viewing-slots/",
        {"from": start.date().isoformat(), "to": start.date().isoformat()},
    ).json()
    assert any(s["starts_at"].startswith(timezone.localtime(start).isoformat()[:16]) for s in slots["days"][0]["slots"])


def test_cancel_inside_cutoff(named_client, named_tenant, bookable_listing):
    booking = make_booking(named_tenant, bookable_listing, timezone.now() + timedelta(minutes=30))
    detail = named_client.get(f"/api/v1/me/viewings/{booking.pk}/").json()
    assert detail["can_cancel"] is False
    res = named_client.post(f"/api/v1/me/viewings/{booking.pk}/cancel/")
    assert res.status_code == 409
    assert res.json()["code"] == "cancel_cutoff_passed"


def test_cancel_twice(named_client, named_tenant, bookable_listing):
    booking = make_booking(named_tenant, bookable_listing, local_at(2, 10), ViewingBooking.Status.CANCELLED_TENANT)
    res = named_client.post(f"/api/v1/me/viewings/{booking.pk}/cancel/")
    assert res.status_code == 409
    assert res.json()["code"] == "not_cancellable"


def test_take_room_fields(named_client, attended_booking):
    body = named_client.get(f"/api/v1/me/viewings/{attended_booking.pk}/").json()
    assert body["can_take_room"] is True and body["deal_id"] is None
    deal = named_client.post("/api/v1/me/deals/", {"booking": attended_booking.pk}, format="json").json()
    body = named_client.get(f"/api/v1/me/viewings/{attended_booking.pk}/").json()
    assert body["can_take_room"] is False and body["deal_id"] == deal["id"]
    listed = named_client.get("/api/v1/me/viewings/").json()["results"]
    assert all("can_take_room" in v and "deal_id" in v for v in listed)
