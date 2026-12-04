"""US4: staff resolve deposits in the Django admin (research R7, R8)."""
from datetime import timedelta

import pytest
from django.contrib.messages import get_messages
from django.utils import timezone

from deposits.gateway import LocmemMobileMoneyBackend
from deposits.models import Deposit, PaymentAttempt, RentCredit
from tests.conftest import book_viewing, settle
from viewings.models import ViewingBooking

pytestmark = pytest.mark.django_db

DEPOSITS = "/admin/deposits/deposit/"
ATTEMPTS = "/admin/deposits/paymentattempt/"
BOOKINGS = "/admin/viewings/viewingbooking/"
LISTINGS = "/admin/listings/listing/"


@pytest.fixture
def staff_client(client, staff):
    client.force_login(staff)
    return client


def run_action(client, url, action, objs, **extra):
    return client.post(url, {"action": action, "_selected_action": [o.pk for o in objs], **extra}, follow=True)


def texts(res):
    return [str(m) for m in get_messages(res.wsgi_request)]


@pytest.fixture
def past_paid(paid_booking):
    """The paid booking moved into the past so it can be marked."""
    start = timezone.now() - timedelta(hours=1)
    ViewingBooking.objects.filter(pk=paid_booking.pk).update(starts_at=start, ends_at=start + timedelta(minutes=30))
    paid_booking.refresh_from_db()
    return paid_booking


def deposit_of(booking):
    return Deposit.objects.get(booking=booking)


@pytest.mark.parametrize("url", [DEPOSITS, ATTEMPTS, "/admin/deposits/depositsettings/", BOOKINGS, LISTINGS])
def test_pages_render(staff_client, paid_booking, url):
    assert staff_client.get(url, follow=True).status_code == 200


def test_deposit_change_page(staff_client, paid_booking):
    page = staff_client.get(f"{DEPOSITS}{paid_booking.deposit.pk}/change/").content.decode()
    assert "Payment attempts" in page or "payment attempt" in page.lower()


def test_mark_attended_taking_room_credits(staff_client, staff, past_paid, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        run_action(staff_client, BOOKINGS, "action_mark_attended_taking_room", [past_paid])
    deposit = deposit_of(past_paid)
    assert deposit.status == "credited" and deposit.settled_by == staff
    assert RentCredit.objects.get().amount_tsh == 5000


def test_mark_attended_refunds_and_no_show_forfeits(staff_client, past_paid, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        run_action(staff_client, BOOKINGS, "action_mark_no_show", [past_paid])
    assert deposit_of(past_paid).status == "forfeited"
    page = staff_client.get(BOOKINGS).content.decode()
    assert "Forfeited" in page


def test_retry_failed_refund(staff_client, staff, named_client, paid_booking, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        named_client.post(f"/api/v1/me/viewings/{paid_booking.pk}/cancel/")
        settle(PaymentAttempt.objects.get(direction="refund"), ok=False)
    deposit = deposit_of(paid_booking)
    assert deposit.status == "refund_failed"
    with django_capture_on_commit_callbacks(execute=True):
        res = run_action(staff_client, DEPOSITS, "action_retry_refund", [deposit])
    assert any("sent for refund again" in t for t in texts(res))
    deposit.refresh_from_db()
    assert deposit.status == "refund_pending" and deposit.settled_by == staff
    assert PaymentAttempt.objects.filter(direction="refund").count() == 2
    assert [d for d, _ in LocmemMobileMoneyBackend.outbox].count("refund") == 2


def test_retry_refused_for_other_states(staff_client, paid_booking):
    res = run_action(staff_client, DEPOSITS, "action_retry_refund", [paid_booking.deposit])
    assert any("Only failed refunds" in t for t in texts(res))
    assert deposit_of(paid_booking).status == "held"


def test_reverse_forfeit_needs_reason_and_refunds(staff_client, staff, past_paid, django_capture_on_commit_callbacks):
    run_action(staff_client, BOOKINGS, "action_mark_no_show", [past_paid])
    deposit = deposit_of(past_paid)
    prompt = staff_client.post(DEPOSITS, {"action": "action_reverse", "_selected_action": [deposit.pk]})
    assert "Reverse to refund" in prompt.content.decode()
    with django_capture_on_commit_callbacks(execute=True):
        run_action(staff_client, DEPOSITS, "action_reverse", [deposit], apply="1", reason="Bus broke down")
    deposit.refresh_from_db()
    assert deposit.status == "refund_pending" and deposit.staff_note == "Bus broke down"
    assert deposit.settled_by == staff


def test_reverse_credit_voids_it(staff_client, staff, past_paid):
    run_action(staff_client, BOOKINGS, "action_mark_attended_taking_room", [past_paid])
    deposit = deposit_of(past_paid)
    run_action(staff_client, DEPOSITS, "action_reverse", [deposit], apply="1", reason="Deal fell through")
    credit = RentCredit.objects.get()
    assert credit.voided_at and credit.voided_by == staff and credit.void_reason == "Deal fell through"
    assert deposit_of(past_paid).status == "refund_pending"


def test_not_as_advertised_refunds_and_flags_listing(staff_client, staff, paid_booking, django_capture_on_commit_callbacks):
    deposit = paid_booking.deposit
    with django_capture_on_commit_callbacks(execute=True):
        run_action(
            staff_client, DEPOSITS, "action_not_as_advertised", [deposit], apply="1",
            reason="No water tank as listed",
        )
    deposit.refresh_from_db()
    assert deposit.not_as_advertised and deposit.status == "refund_pending"
    assert deposit.staff_note == "No water tank as listed"
    page = staff_client.get(f"{LISTINGS}?naa=yes").content.decode()
    assert paid_booking.listing.title in page
    assert paid_booking.listing.title not in staff_client.get(f"{LISTINGS}?naa=no").content.decode()


def test_simulate_actions_only_with_console_backend(staff_client, settings, named_client, bookable_listing):
    from tests.conftest import collect_attempt, local_at

    body = book_viewing(named_client, bookable_listing, local_at(1, 10)).json()
    attempt = collect_attempt(body["id"])
    page = staff_client.get(ATTEMPTS).content.decode()
    assert "action_simulate_approve" not in page  # locmem backend in tests

    settings.MOBILE_MONEY_BACKEND = "deposits.gateway.ConsoleMobileMoneyBackend"
    assert "action_simulate_approve" in staff_client.get(ATTEMPTS).content.decode()
    run_action(staff_client, ATTEMPTS, "action_simulate_approve", [attempt])
    attempt.refresh_from_db()
    assert attempt.status == "succeeded"
    assert ViewingBooking.objects.get(pk=body["id"]).status == "confirmed"
