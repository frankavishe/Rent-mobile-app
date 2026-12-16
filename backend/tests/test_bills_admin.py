"""US2: staff recover failed bill deliveries and refunds in the admin (FR-008)."""
from datetime import timedelta

import pytest
from django.contrib.messages import get_messages

from accounts.sms import LocmemSmsBackend
from bills import services
from bills.models import BillPayment
from tests.conftest import bill_payment, settle_bill

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("run_commits")]

URL = "/admin/bills/billpurchase/"


@pytest.fixture
def staff_client(client, staff):
    client.force_login(staff)
    return client


@pytest.fixture
def refund_failed(failed_delivery):
    services.process(failed_delivery.refund_due_at + timedelta(seconds=1))
    settle_bill(bill_payment(failed_delivery, "refund"), ok=False)
    failed_delivery.refresh_from_db()
    assert failed_delivery.status == "refund_failed"
    return failed_delivery


def texts(res):
    return [str(m) for m in get_messages(res.wsgi_request)]


def act(client, action, purchase, **extra):
    return client.post(URL, {"action": action, "_selected_action": [purchase.pk], **extra}, follow=True)


@pytest.mark.parametrize("query", ["", "?status__exact=delivery_failed", "?kind__exact=luku", "?q=0123"])
def test_changelist_and_filters_render(staff_client, failed_delivery, query):
    res = staff_client.get(URL + query)
    assert res.status_code == 200
    assert failed_delivery.number.encode() in res.content


def test_change_page_is_read_only(staff_client, failed_delivery):
    res = staff_client.get(f"{URL}{failed_delivery.pk}/change/")
    assert res.status_code == 200 and b"Attempt 1" in res.content
    assert staff_client.get(f"{URL}add/").status_code == 403


def test_retry_delivery_action_delivers(staff_client, failed_delivery):
    res = act(staff_client, "action_retry_delivery", failed_delivery)
    failed_delivery.refresh_from_db()
    assert failed_delivery.status == "delivered" and failed_delivery.token
    assert any("delivery retried" in t for t in texts(res))
    assert bill_payment(failed_delivery, "refund") is None


def test_retry_delivery_that_fails_again_warns(staff_client, failed_delivery):
    from bills.provider import LocmemBillPayBackend

    LocmemBillPayBackend.fail_next = True
    res = act(staff_client, "action_retry_delivery", failed_delivery)
    failed_delivery.refresh_from_db()
    assert failed_delivery.status == "delivery_failed" and failed_delivery.delivery_attempts == 2
    assert any("delivery failed again" in t for t in texts(res))


def test_retry_delivery_refused_once_refund_started(staff_client, failed_delivery):
    services.process(failed_delivery.refund_due_at + timedelta(seconds=1))
    res = act(staff_client, "action_retry_delivery", failed_delivery)
    failed_delivery.refresh_from_db()
    assert failed_delivery.status == "refund_pending" and failed_delivery.token == ""
    assert any("Only purchases whose delivery failed" in t for t in texts(res))


def test_retry_delivery_refused_for_delivered(paid_purchase, staff):
    with pytest.raises(services.ActionRefused):
        services.retry_delivery(paid_purchase, staff)


def test_retry_refund_only_for_failed_refunds(staff_client, failed_delivery, staff):
    with pytest.raises(services.ActionRefused):
        services.retry_refund(failed_delivery, staff)
    res = act(staff_client, "action_retry_refund", failed_delivery)
    assert any("Only failed refunds" in t for t in texts(res))


def test_retry_refund_action(staff_client, refund_failed, staff):
    act(staff_client, "action_retry_refund", refund_failed)
    refund_failed.refresh_from_db()
    assert refund_failed.status == "refund_pending"
    refund = bill_payment(refund_failed, "refund")
    assert refund.status == "pending" and refund.created_by == staff
    assert refund.amount_tsh == refund_failed.total_tsh


def test_manual_refund_shows_form_then_needs_reference(staff_client, refund_failed):
    res = act(staff_client, "action_manual_refund", refund_failed)
    assert b"Reference of the transfer you made" in res.content
    act(staff_client, "action_manual_refund", refund_failed, apply="1", reason="")
    refund_failed.refresh_from_db()
    assert refund_failed.status == "refund_failed"


def test_manual_refund_records_who_and_reference(staff_client, refund_failed, staff):
    sms_before = len(LocmemSmsBackend.outbox)
    act(staff_client, "action_manual_refund", refund_failed, apply="1", reason="NMB-778899")
    refund_failed.refresh_from_db()
    assert refund_failed.status == "refunded" and refund_failed.refunded_at is not None
    manual = BillPayment.objects.get(purchase=refund_failed, status="manual")
    assert manual.provider_ref == "NMB-778899" and manual.created_by == staff
    assert manual.resolved_at is not None and manual.amount_tsh == refund_failed.total_tsh
    assert len(LocmemSmsBackend.outbox) == sms_before + 1


def test_manual_refund_refused_in_other_states(failed_delivery, staff):
    with pytest.raises(services.ActionRefused):
        services.record_manual_refund(failed_delivery, staff, "REF-1")
    with pytest.raises(services.ActionRefused):
        services.record_manual_refund(failed_delivery, staff, "  ")


def test_saved_accounts_and_settings_admins(staff_client):
    assert staff_client.get("/admin/bills/savedaccount/").status_code == 200
    assert staff_client.get("/admin/bills/savedaccount/add/").status_code == 403
    assert staff_client.get("/admin/bills/billsettings/").status_code == 200
