"""US5: the tenant pays the oldest open month; results split, refund or count as duplicates (R9)."""
from datetime import timedelta

import pytest
from django.utils import timezone

from deposits.gateway import LocmemMobileMoneyBackend
from rent import schedule, services
from rent.models import RentMonth, RentPayment, RentPayout
from viewings.models import NotificationLog

from .conftest import open_month, pay_rent, rent_payment, settle_rent

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("run_commits")]


@pytest.fixture
def client_(api_client, managed_tenancy):
    api_client.force_authenticate(managed_tenancy.deal.tenant)
    return api_client


def collects():
    return [a for d, a in LocmemMobileMoneyBackend.outbox if d == "collect" and isinstance(a, RentPayment)]


def refunds():
    return [a for d, a in LocmemMobileMoneyBackend.outbox if d == "refund" and isinstance(a, RentPayment)]


def test_wallet_pay_creates_pending_payment(client_, managed_tenancy):
    month = open_month(managed_tenancy)
    res = pay_rent(client_, month)
    assert res.status_code == 201, res.json()
    body = res.json()
    assert body["status"] == "pending" and body["bank"] is None
    assert body["amount_tsh"] == month.amount_tsh
    payment = RentPayment.objects.get(pk=body["id"])
    assert payment.amount_tsh == month.amount_tsh and payment.direction == "collect"
    assert [a.pk for a in collects()] == [payment.pk]


def test_gateway_down_saves_nothing(client_, managed_tenancy):
    LocmemMobileMoneyBackend.fail_next = True
    res = pay_rent(client_, open_month(managed_tenancy))
    assert res.status_code == 503 and res.json()["code"] == "payment_unavailable"
    assert not RentPayment.objects.exists()


def test_bank_pay_gives_instructions_without_gateway(client_, managed_tenancy):
    month = open_month(managed_tenancy)
    res = pay_rent(client_, month, method="bank")
    assert res.status_code == 201
    bank = res.json()["bank"]
    assert bank["reference"].startswith(f"RM-{month.pk}-") and len(bank["reference"]) == len(f"RM-{month.pk}-") + 4
    assert {"bank_name", "account_name", "account_number"} <= set(bank)
    assert collects() == []


def test_invalid_method_or_phone(client_, managed_tenancy):
    month = open_month(managed_tenancy)
    assert pay_rent(client_, month, method="cash").json()["code"] == "invalid_provider"
    assert pay_rent(client_, month, payer_phone="123").json()["code"] == "invalid_phone"


def test_not_oldest(client_, managed_tenancy):
    res = pay_rent(client_, open_month(managed_tenancy, 1))
    assert res.status_code == 409 and res.json()["code"] == "not_oldest"


def test_too_early(client_, managed_tenancy):
    RentMonth.objects.filter(tenancy=managed_tenancy, period_index__lt=2).update(status="paid_outside")
    res = pay_rent(client_, open_month(managed_tenancy, 2))  # due in two months
    assert res.status_code == 409 and res.json()["code"] == "too_early"
    nxt = open_month(managed_tenancy, 1)
    RentMonth.objects.filter(pk=nxt.pk).update(status="open")
    assert pay_rent(client_, nxt).status_code == 201  # one month ahead is fine


def test_paused(client_, managed_tenancy, staff):
    services.pause(managed_tenancy, staff, "Dispute")
    res = pay_rent(client_, open_month(managed_tenancy))
    assert res.status_code == 409 and res.json()["code"] == "management_paused"


@pytest.mark.parametrize("status", ["paid", "paid_outside", "cancelled"])
def test_not_payable(client_, managed_tenancy, status):
    month = open_month(managed_tenancy)
    RentMonth.objects.filter(pk=month.pk).update(status=status)
    res = pay_rent(client_, month)
    assert res.status_code == 409 and res.json()["code"] == "not_payable"


def test_payment_pending_then_replaceable_after_five_minutes(client_, managed_tenancy):
    month = open_month(managed_tenancy)
    assert pay_rent(client_, month).status_code == 201
    res = pay_rent(client_, month)
    assert res.status_code == 409 and res.json()["code"] == "payment_pending"
    RentPayment.objects.update(created_at=timezone.now() - timedelta(minutes=6))
    assert pay_rent(client_, month).status_code == 201
    assert RentPayment.objects.filter(status="closed").count() == 1


def test_bank_pending_is_replaced_at_once(client_, managed_tenancy):
    month = open_month(managed_tenancy)
    pay_rent(client_, month, method="bank")
    assert pay_rent(client_, month).status_code == 201


def test_ended_tenancy_kept_months_payable(client_, managed_tenancy, staff):
    services.end_management(managed_tenancy, staff, "Moved out", cancel_open_months=False)
    assert pay_rent(client_, open_month(managed_tenancy)).status_code == 201


def test_ended_tenancy_cancelled_month_not_payable(client_, managed_tenancy, staff):
    services.end_management(managed_tenancy, staff, "Moved out", cancel_open_months=True)
    assert pay_rent(client_, open_month(managed_tenancy)).json()["code"] == "not_payable"


def test_exact_success_marks_paid_and_splits(client_, managed_tenancy):
    month = open_month(managed_tenancy)
    pay_rent(client_, month)
    assert settle_rent(rent_payment(month)) == "applied"
    month.refresh_from_db()
    fee, share = schedule.split_fee(month.amount_tsh, managed_tenancy.fee_percent)
    assert month.status == "paid" and month.method == "mpesa" and month.paid_at is not None
    assert (month.fee_tsh, month.landlord_tsh) == (fee, share)
    assert month.fee_tsh + month.landlord_tsh == month.amount_tsh
    assert RentPayout.objects.get(month=month).amount_tsh == share
    receipt = NotificationLog.objects.get(kind=NotificationLog.Kind.RENT_PAID)
    assert receipt.recipient_role == "tenant"


def test_duplicate_result(client_, managed_tenancy):
    month = open_month(managed_tenancy)
    pay_rent(client_, month)
    payment = rent_payment(month)
    settle_rent(payment)
    assert settle_rent(payment) == "duplicate"
    payment.refresh_from_db()
    assert payment.duplicate_results == 1
    assert RentPayout.objects.filter(month=month).count() == 1


def test_wrong_amount_is_refunded(client_, managed_tenancy):
    month = open_month(managed_tenancy)
    pay_rent(client_, month)
    payment = rent_payment(month)
    assert settle_rent(payment, amount=1000) == "refunded"
    month.refresh_from_db()
    assert month.status == "open"
    refund = rent_payment(month, "refund")
    assert refund.amount_tsh == 1000 and refund.refund_of == payment
    assert [a.pk for a in refunds()] == [refund.pk]
    assert NotificationLog.objects.filter(kind=NotificationLog.Kind.RENT_REFUNDED).count() == 1


@pytest.mark.parametrize("status", ["paid_outside", "cancelled"])
def test_success_on_closed_month_is_refunded(client_, managed_tenancy, status):
    month = open_month(managed_tenancy)
    pay_rent(client_, month)
    RentMonth.objects.filter(pk=month.pk).update(status=status)
    assert settle_rent(rent_payment(month)) == "refunded"
    assert rent_payment(month, "refund").amount_tsh == month.amount_tsh
    assert not RentPayout.objects.exists()


def test_late_success_on_replaced_attempt_is_refunded(client_, managed_tenancy):
    month = open_month(managed_tenancy)
    pay_rent(client_, month, method="bank")
    first = rent_payment(month)
    pay_rent(client_, month)
    second = rent_payment(month)
    settle_rent(second)
    assert settle_rent(first) == "refunded"
    month.refresh_from_db()
    assert month.status == "paid"
    assert RentPayout.objects.count() == 1


def test_decline_keeps_month_open_and_can_pay_again(client_, managed_tenancy):
    month = open_month(managed_tenancy)
    pay_rent(client_, month)
    settle_rent(rent_payment(month), ok=False)
    month.refresh_from_db()
    assert month.status == "open"
    assert pay_rent(client_, month).status_code == 201


def test_success_while_paused_is_applied(client_, managed_tenancy, staff):
    month = open_month(managed_tenancy)
    pay_rent(client_, month)
    services.pause(managed_tenancy, staff, "Dispute")
    assert settle_rent(rent_payment(month)) == "applied"
    month.refresh_from_db()
    assert month.status == "paid"


def test_bank_refund_waits_for_staff(client_, managed_tenancy, staff):
    month = open_month(managed_tenancy)
    pay_rent(client_, month, method="bank")
    settle_rent(rent_payment(month), amount=500)
    refund = rent_payment(month, "refund")
    assert refund.method == "bank" and refund.status == "pending" and refunds() == []
    services.mark_refunded_manually(refund, staff, "CRDB-123")
    refund.refresh_from_db()
    assert refund.status == "manual"


def test_retry_failed_refund(client_, managed_tenancy, staff):
    month = open_month(managed_tenancy)
    pay_rent(client_, month)
    LocmemMobileMoneyBackend.fail_next = True
    settle_rent(rent_payment(month), amount=700)
    failed = rent_payment(month, "refund")
    assert failed.status == "failed"
    retried = services.retry_refund(failed, staff)
    assert retried.amount_tsh == 700 and retried.status == "pending"
    assert [a.pk for a in refunds()] == [retried.pk]
    with pytest.raises(services.ActionRefused):
        services.retry_refund(retried, staff)
