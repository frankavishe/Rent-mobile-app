"""US1: paying the deposit to secure a viewing (research R3, R4, R5)."""
from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.sms import LocmemSmsBackend
from deposits.gateway import LocmemMobileMoneyBackend
from deposits.models import Deposit, DepositSettings, PaymentAttempt
from tests.conftest import PAYER_PHONE, book_viewing, collect_attempt, local_at, settle
from viewings import services
from viewings.models import NotificationLog, ViewingBooking

pytestmark = pytest.mark.django_db

TENANT_PHONE = "+255712345678"


def slot_starts(client, listing):
    days = client.get(f"/api/v1/listings/{listing.pk}/viewing-slots/").json()["days"]
    return {s["starts_at"] for d in days for s in d["slots"]}


def sms_to(phone):
    return [m for p, m in LocmemSmsBackend.outbox if p == phone]


def test_booking_holds_slot_and_requests_payment(named_client, bookable_listing, landlord, django_capture_on_commit_callbacks):
    start = local_at(1, 10)
    with django_capture_on_commit_callbacks(execute=True):
        res = book_viewing(named_client, bookable_listing, start, payer_phone="0754123456")
    assert res.status_code == 201, res.content
    body = res.json()
    assert body["status"] == "awaiting_payment"
    assert body["hold_expires_at"] is not None
    assert body["deposit"] == {
        "id": body["deposit"]["id"], "status": "awaiting_payment", "amount_tsh": 5000,
        "provider": "mpesa", "payer_phone_masked": "•••• 456",
    }
    [(direction, attempt)] = LocmemMobileMoneyBackend.outbox
    assert direction == "collect" and attempt.amount_tsh == 5000 and attempt.phone == PAYER_PHONE
    assert sms_to(landlord.phone) == []  # no alert before payment (SC-004)
    assert NotificationLog.objects.count() == 0
    assert timezone.localtime(start).isoformat() not in slot_starts(named_client, bookable_listing)


def test_slots_response_carries_deposit_amount(api_client, bookable_listing):
    assert api_client.get(f"/api/v1/listings/{bookable_listing.pk}/viewing-slots/").json()[
        "deposit_amount_tsh"
    ] == 5000


def test_approved_payment_confirms_and_alerts(named_client, bookable_listing, landlord, django_capture_on_commit_callbacks):
    res = book_viewing(named_client, bookable_listing, local_at(1, 10))
    with django_capture_on_commit_callbacks(execute=True):
        assert settle(collect_attempt(res.json()["id"])) == "applied"
    booking = ViewingBooking.objects.get()
    assert booking.status == "confirmed" and booking.hold_expires_at is None
    assert booking.deposit.status == "held" and booking.deposit.held_at
    assert len(sms_to(landlord.phone)) == 1
    [confirmation] = sms_to(TENANT_PHONE)
    assert "TSh 5,000" in confirmation
    detail = named_client.get(f"/api/v1/me/viewings/{booking.pk}/").json()
    assert detail["deposit"]["status"] == "held" and detail["hold_expires_at"] is None


def test_declined_payment_releases_slot(named_client, bookable_listing, landlord, django_capture_on_commit_callbacks):
    start = local_at(1, 10)
    res = book_viewing(named_client, bookable_listing, start)
    with django_capture_on_commit_callbacks(execute=True):
        settle(collect_attempt(res.json()["id"]), ok=False)
    booking = ViewingBooking.objects.get()
    assert booking.status == "expired" and booking.deposit.status == "payment_failed"
    assert sms_to(landlord.phone) == []
    assert NotificationLog.objects.get().kind == "payment_failed"
    assert timezone.localtime(start).isoformat() in slot_starts(named_client, bookable_listing)
    past = named_client.get("/api/v1/me/viewings/", {"scope": "past"}).json()["results"]
    assert past[0]["status"] == "expired" and past[0]["deposit"]["status"] == "payment_failed"


def test_one_payment_in_progress_per_tenant(named_client, bookable_listing, make_listing, make_window):
    from datetime import time

    other = make_listing(title="Studio")
    make_window(other, timezone.localdate().weekday(), time(8), time(20))
    for weekday in range(7):
        make_window(other, weekday, time(8), time(20))
    assert book_viewing(named_client, bookable_listing, local_at(1, 10)).status_code == 201
    res = book_viewing(named_client, other, local_at(2, 10))
    assert res.status_code == 409 and res.json()["code"] == "payment_in_progress"


def test_live_hold_blocks_other_tenants(named_client, bookable_listing):
    from accounts.models import User

    start = local_at(1, 10)
    book_viewing(named_client, bookable_listing, start)
    other = User.objects.create_user("+255713000009", full_name="Other")
    api_client = APIClient()  # the api_client fixture is the same object as named_client
    api_client.force_authenticate(other)
    res = book_viewing(api_client, bookable_listing, start)
    assert res.status_code == 409 and res.json()["code"] == "slot_taken"


def test_gateway_down_creates_nothing(named_client, bookable_listing):
    LocmemMobileMoneyBackend.fail_next = True
    res = book_viewing(named_client, bookable_listing, local_at(1, 10))
    assert res.status_code == 503 and res.json()["code"] == "payment_unavailable"
    assert not ViewingBooking.objects.exists() and not Deposit.objects.exists()


@pytest.mark.parametrize("field,value,code", [
    ("provider", "tigo", "invalid_provider"),
    ("provider", "", "invalid_provider"),
    ("payer_phone", "12345", "invalid_phone"),
])
def test_invalid_payment_details(named_client, bookable_listing, field, value, code):
    kwargs = {field: value}
    res = book_viewing(named_client, bookable_listing, local_at(1, 10), **kwargs)
    assert res.status_code == 400 and res.json()["code"] == code


def test_hold_expiry_then_late_payment_is_refunded(named_client, bookable_listing, landlord, django_capture_on_commit_callbacks):
    start = local_at(1, 10)
    res = book_viewing(named_client, bookable_listing, start)
    later = timezone.now() + timedelta(minutes=11)
    with django_capture_on_commit_callbacks(execute=True):
        assert services.expire_holds(later) == 1
        assert services.expire_holds(later) == 0  # idempotent
    booking = ViewingBooking.objects.get()
    assert booking.status == "expired" and booking.deposit.status == "payment_failed"
    assert timezone.localtime(start).isoformat() in slot_starts(named_client, bookable_listing)

    with django_capture_on_commit_callbacks(execute=True):
        settle(collect_attempt(booking.pk))
    booking.deposit.refresh_from_db()
    assert booking.deposit.status == "refund_pending"
    assert [d for d, _ in LocmemMobileMoneyBackend.outbox] == ["collect", "refund"]
    assert sms_to(landlord.phone) == []


def test_stale_hold_does_not_block_new_booking(named_client, bookable_listing):
    from accounts.models import User

    start = local_at(1, 10)
    book_viewing(named_client, bookable_listing, start)
    ViewingBooking.objects.update(hold_expires_at=timezone.now() - timedelta(seconds=1))
    other = User.objects.create_user("+255713000009", full_name="Other")
    api_client = APIClient()  # the api_client fixture is the same object as named_client
    api_client.force_authenticate(other)
    assert book_viewing(api_client, bookable_listing, start).status_code == 201
    assert ViewingBooking.objects.get(tenant__full_name="Asha Mwinyi").status == "expired"
    # The first tenant can book again: their stale hold no longer counts as in progress.
    res = book_viewing(named_client, bookable_listing, local_at(2, 10))
    assert res.status_code == 201, res.json()


def test_amount_setting_applies_to_new_bookings_only(named_client, bookable_listing):
    first = book_viewing(named_client, bookable_listing, local_at(1, 10)).json()
    settle(collect_attempt(first["id"]))
    s = DepositSettings.current()
    s.amount_tsh = 7000
    s.save()
    second = book_viewing(named_client, bookable_listing, local_at(1, 12))
    # listing_already_booked: use the API error to prove rules still apply, then check amounts.
    assert second.status_code == 409
    assert Deposit.objects.get().amount_tsh == 5000
    assert DepositSettings.current().amount_tsh == 7000


def test_new_amount_used_for_next_deposit(named_client, bookable_listing):
    s = DepositSettings.current()
    s.amount_tsh = 7000
    s.save()
    body = book_viewing(named_client, bookable_listing, local_at(1, 10)).json()
    assert body["deposit"]["amount_tsh"] == 7000
    assert PaymentAttempt.objects.get().amount_tsh == 7000


def test_cancel_while_awaiting_payment_moves_no_money(named_client, bookable_listing, django_capture_on_commit_callbacks):
    body = book_viewing(named_client, bookable_listing, local_at(1, 10)).json()
    with django_capture_on_commit_callbacks(execute=True):
        res = named_client.post(f"/api/v1/me/viewings/{body['id']}/cancel/")
    assert res.status_code == 200 and res.json()["status"] == "expired"
    assert res.json()["deposit"]["status"] == "payment_failed"
    assert NotificationLog.objects.count() == 0
    assert [d for d, _ in LocmemMobileMoneyBackend.outbox] == ["collect"]


def test_upcoming_lists_live_hold(named_client, bookable_listing):
    body = book_viewing(named_client, bookable_listing, local_at(1, 10)).json()
    upcoming = named_client.get("/api/v1/me/viewings/").json()["results"]
    assert [v["id"] for v in upcoming] == [body["id"]]

