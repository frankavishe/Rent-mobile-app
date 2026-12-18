"""Dashboard queue counts (T046)."""

from datetime import datetime, time, timedelta

import pytest
from django.utils import timezone

from deposits.models import Deposit
from listings.models import Listing
from rent.models import RentMonth
from viewings.models import ViewingBooking

pytestmark = pytest.mark.django_db

URL = "/api/v1/staff/dashboard/"
KEYS = {
    "listings_draft", "visits_submitted", "requests_new", "viewings_today", "deals_requested",
    "deals_awaiting_landlord", "payouts_failed", "payouts_needs_details", "refunds_failed",
    "rent_overdue", "moves_to_quote", "financing_awaiting_decision", "commissions_owed", "by_app",
}


def test_empty_dashboard(staff_client):
    data = staff_client.get(URL).data
    assert set(data) == KEYS
    assert all(v == 0 for k, v in data.items() if k != "by_app")
    assert data["by_app"]["refunds_failed"] == {
        "deposits": 0, "deals": 0, "rent": 0, "bills": 0, "moving": 0
    }


def test_listing_request_and_deal_counts(staff_client, make_listing, make_request, requested_deal):
    make_listing(status=Listing.Status.DRAFT, title="Draft one")
    make_listing(status=Listing.Status.DRAFT, title="Draft two")
    make_request()
    data = staff_client.get(URL).data
    assert data["listings_draft"] == Listing.objects.filter(status="draft").count() == 2
    assert data["requests_new"] == 1
    assert data["deals_requested"] == 1


def _at(day, hour, minute=0):
    return timezone.make_aware(datetime.combine(day, time(hour, minute)))


def test_viewings_today_uses_the_eat_day(staff_client, make_listing, tenant):
    listing = make_listing()
    today = timezone.localdate()
    for i, start in enumerate([
        _at(today, 0, 30),                       # today 00:30 EAT (21:30 UTC yesterday)
        _at(today, 23, 0),                       # today 23:00 EAT
        _at(today + timedelta(days=1), 0, 30),   # tomorrow 00:30 EAT (21:30 UTC today)
    ]):
        ViewingBooking.objects.create(
            tenant=tenant, listing=listing, starts_at=start, ends_at=start + timedelta(minutes=30),
            status=ViewingBooking.Status.CONFIRMED,
        )
    assert staff_client.get(URL).data["viewings_today"] == 2


def test_refunds_failed_and_rent_overdue(staff_client, paid_booking, managed_tenancy):
    Deposit.objects.filter(pk=paid_booking.deposit.pk).update(status=Deposit.Status.REFUND_FAILED)
    month = managed_tenancy.months.order_by("period_index").first()
    RentMonth.objects.filter(pk=month.pk).update(due_date=timezone.localdate() - timedelta(days=8))
    data = staff_client.get(URL).data
    assert data["refunds_failed"] == 1
    assert data["by_app"]["refunds_failed"]["deposits"] == 1
    assert data["rent_overdue"] == 1


def test_addon_queues(staff_client, move_request, sent_application):
    data = staff_client.get(URL).data
    assert data["moves_to_quote"] == 1
    assert data["financing_awaiting_decision"] == 1
