"""Provider callbacks: signature, idempotency, unknown requests, amount mismatch (research R2)."""
import uuid

import pytest

from deposits.gateway import LocmemMobileMoneyBackend
from deposits.models import PaymentAttempt
from tests.conftest import book_viewing, collect_attempt, local_at, post_callback
from viewings.models import ViewingBooking

pytestmark = pytest.mark.django_db


@pytest.fixture
def pending(named_client, bookable_listing):
    body = book_viewing(named_client, bookable_listing, local_at(1, 10)).json()
    return collect_attempt(body["id"])


def payload(attempt, status="succeeded", amount=None):
    return {
        "request_id": str(attempt.request_id), "provider_ref": "MP241204ABC", "status": status,
        "amount_tsh": attempt.amount_tsh if amount is None else amount, "error": "",
    }


def test_signed_callback_applies(api_client, pending, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        res = post_callback(api_client, payload(pending))
    assert res.status_code == 200 and res.json() == {"result": "applied"}
    pending.refresh_from_db()
    assert pending.status == "succeeded" and pending.provider_ref == "MP241204ABC"
    assert ViewingBooking.objects.get().status == "confirmed"


@pytest.mark.parametrize("kwargs", [{"secret": "wrong"}, {"signature": ""}, {"signature": "abc"}])
def test_bad_signature_is_rejected(api_client, pending, kwargs):
    res = post_callback(api_client, payload(pending), **kwargs)
    assert res.status_code == 403 and res.json()["code"] == "bad_signature"
    pending.refresh_from_db()
    assert pending.status == "pending"


def test_duplicate_callback_is_ignored(api_client, pending):
    assert post_callback(api_client, payload(pending)).json() == {"result": "applied"}
    res = post_callback(api_client, payload(pending, status="failed"))
    assert res.status_code == 200 and res.json() == {"result": "duplicate"}
    pending.refresh_from_db()
    assert pending.status == "succeeded" and pending.duplicate_results == 1
    assert pending.deposit.status == "held"


def test_unknown_request_is_not_found(api_client, pending):
    body = payload(pending)
    body["request_id"] = str(uuid.uuid4())
    res = post_callback(api_client, body)
    assert res.status_code == 404


def test_malformed_body_is_invalid(api_client, pending):
    res = post_callback(api_client, {"request_id": "not-a-uuid", "status": "maybe"})
    assert res.status_code == 400


def test_amount_mismatch_is_refunded_and_flagged(api_client, pending, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        res = post_callback(api_client, payload(pending, amount=3000))
    assert res.status_code == 200
    deposit = pending.deposit
    deposit.refresh_from_db()
    assert deposit.needs_review and deposit.status == "refund_pending"
    assert ViewingBooking.objects.get().status == "expired"
    refund = PaymentAttempt.objects.get(direction="refund")
    assert refund.amount_tsh == 3000
    assert [d for d, _ in LocmemMobileMoneyBackend.outbox] == ["collect", "refund"]


def test_failed_callback_expires_booking(api_client, pending, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        post_callback(api_client, payload(pending, status="failed"))
    assert ViewingBooking.objects.get().status == "expired"
    pending.deposit.refresh_from_db()
    assert pending.deposit.status == "payment_failed"


def test_refund_callbacks(api_client, named_client, paid_booking, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        named_client.post(f"/api/v1/me/viewings/{paid_booking.pk}/cancel/")
    refund = PaymentAttempt.objects.get(direction="refund")
    with django_capture_on_commit_callbacks(execute=True):
        assert post_callback(api_client, payload(refund)).json() == {"result": "applied"}
    paid_booking.deposit.refresh_from_db()
    assert paid_booking.deposit.status == "refunded"
    assert post_callback(api_client, payload(refund)).json() == {"result": "duplicate"}
