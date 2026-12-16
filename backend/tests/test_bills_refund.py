"""Failed deliveries: the staff retry window, then an automatic full refund (US1/US2, R3)."""
from datetime import timedelta

import pytest
from django.utils import timezone

from accounts.sms import LocmemSmsBackend
from bills import services
from bills.provider import LocmemBillPayBackend
from tests.conftest import bill_payment, settle_bill

pytestmark = pytest.mark.django_db


@pytest.fixture
def failed_delivery(bill_purchase, run_commits):
    LocmemBillPayBackend.fail_next = True
    settle_bill(bill_payment(bill_purchase))
    bill_purchase.refresh_from_db()
    assert bill_purchase.status == "delivery_failed"
    return bill_purchase


def test_failure_sets_refund_due(failed_delivery):
    assert failed_delivery.refund_due_at is not None
    assert failed_delivery.delivery_attempts == 1 and "Attempt 1" in failed_delivery.delivery_error


def test_process_waits_for_the_window(failed_delivery):
    assert services.process(timezone.now() + timedelta(minutes=5)) == 0
    failed_delivery.refresh_from_db()
    assert failed_delivery.status == "delivery_failed"


def test_process_refunds_full_total_after_window(failed_delivery, named_tenant):
    assert services.process(failed_delivery.refund_due_at + timedelta(seconds=1)) == 1
    failed_delivery.refresh_from_db()
    assert failed_delivery.status == "refund_pending"
    refund = bill_payment(failed_delivery, "refund")
    assert refund.amount_tsh == failed_delivery.total_tsh == 10_500
    settle_bill(refund)
    failed_delivery.refresh_from_db()
    assert failed_delivery.status == "refunded" and failed_delivery.refunded_at is not None
    assert "10,500" in LocmemSmsBackend.outbox[-1][1]
    # Idempotent: nothing more to do.
    assert services.process(failed_delivery.refund_due_at + timedelta(hours=1)) == 0


def test_staff_retry_in_window_delivers_without_refund(failed_delivery, staff):
    services.retry_delivery(failed_delivery, staff)
    failed_delivery.refresh_from_db()
    assert failed_delivery.status == "delivered" and failed_delivery.delivery_attempts == 2
    assert services.process(failed_delivery.refund_due_at + timedelta(seconds=1)) == 0
    assert bill_payment(failed_delivery, "refund") is None


def test_never_delivered_after_refund_started(failed_delivery, staff):
    services.process(failed_delivery.refund_due_at + timedelta(seconds=1))
    with pytest.raises(services.ActionRefused):
        services.retry_delivery(failed_delivery, staff)
    failed_delivery.refresh_from_db()
    assert failed_delivery.status == "refund_pending" and failed_delivery.token == ""


def test_failed_refund_can_be_retried(failed_delivery, staff):
    services.process(failed_delivery.refund_due_at + timedelta(seconds=1))
    settle_bill(bill_payment(failed_delivery, "refund"), ok=False)
    failed_delivery.refresh_from_db()
    assert failed_delivery.status == "refund_failed"
    services.retry_refund(failed_delivery, staff)
    failed_delivery.refresh_from_db()
    assert failed_delivery.status == "refund_pending"
    settle_bill(bill_payment(failed_delivery, "refund"))
    failed_delivery.refresh_from_db()
    assert failed_delivery.status == "refunded"
