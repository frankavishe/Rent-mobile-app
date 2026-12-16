"""Paying and delivering bills (US1, FR-003..FR-007; research R3/R4)."""
import pytest

from accounts.sms import LocmemSmsBackend
from bills.models import BillPayment, BillPurchase, BillSettings
from bills.provider import LocmemBillPayBackend
from deposits.gateway import LocmemMobileMoneyBackend
from tests.conftest import DAWASA_ACCOUNT, PAYER_PHONE, bill_payment, buy_bill, post_callback, settle_bill
from viewings.models import NotificationLog

pytestmark = pytest.mark.django_db


def test_create_purchase_collects_amount_plus_fee(named_client, named_tenant):
    res = buy_bill(named_client, amount=10_000)
    assert res.status_code == 201, res.json()
    body = res.json()
    assert body["amount_tsh"] == 10_000 and body["fee_tsh"] == 500 and body["total_tsh"] == 10_500
    assert body["status"] == "awaiting_payment" and body["token"] == ""
    assert body["provider"] == "mpesa" and body["payer_phone_masked"].endswith(PAYER_PHONE[-3:])
    direction, attempt = LocmemMobileMoneyBackend.outbox[-1]
    assert direction == "collect" and attempt.amount_tsh == 10_500


def test_fee_is_snapshotted(named_client):
    cfg = BillSettings.current()
    cfg.fee_tsh = 700
    cfg.save()
    assert buy_bill(named_client).json()["fee_tsh"] == 700


@pytest.mark.parametrize("amount", [999, 500_001, 0])
def test_luku_amount_limits(named_client, amount):
    res = buy_bill(named_client, amount=amount)
    assert res.status_code == 400 and res.json()["code"] == "amount_out_of_range"
    assert not BillPurchase.objects.exists()


def test_dawasa_cannot_overpay_or_pay_zero(named_client):
    LocmemBillPayBackend.outstanding = 20_000
    res = buy_bill(named_client, kind="dawasa", number=DAWASA_ACCOUNT, amount=20_001)
    assert res.status_code == 400 and res.json()["code"] == "amount_out_of_range"
    assert buy_bill(named_client, kind="dawasa", number=DAWASA_ACCOUNT, amount=5_000).status_code == 201
    LocmemBillPayBackend.outstanding = 0
    res = buy_bill(named_client, kind="dawasa", number=DAWASA_ACCOUNT, amount=5_000)
    assert res.status_code == 400 and res.json()["code"] == "nothing_to_pay"


def test_invalid_wallet_and_phone(named_client):
    assert buy_bill(named_client, provider="paypal").json()["code"] == "invalid_provider"
    assert buy_bill(named_client, payer_phone="12").json()["code"] == "invalid_phone"


def test_gateway_down_saves_nothing(named_client):
    LocmemMobileMoneyBackend.fail_next = True
    res = buy_bill(named_client)
    assert res.status_code == 503 and res.json()["code"] == "payment_unavailable"
    assert not BillPurchase.objects.exists() and not BillPayment.objects.exists()


def test_approved_payment_delivers_token_and_sms(bill_purchase, run_commits, named_tenant):
    assert settle_bill(bill_payment(bill_purchase)) == "applied"
    bill_purchase.refresh_from_db()
    assert bill_purchase.status == "delivered" and len(bill_purchase.token) == 20
    assert LocmemBillPayBackend.outbox == [bill_purchase.pk]
    to, body = LocmemSmsBackend.outbox[-1]
    assert to == named_tenant.phone and bill_purchase.token[:4] in body
    log = NotificationLog.objects.get(kind="bill_delivered")
    assert log.booking is None and log.subject == f"bill:{bill_purchase.pk}"


def test_duplicate_callback_delivers_once(api_client, bill_purchase, run_commits):
    payment = bill_payment(bill_purchase)
    body = {"request_id": str(payment.request_id), "status": "succeeded", "amount_tsh": payment.amount_tsh}
    assert post_callback(api_client, body).json() == {"result": "applied"}
    assert post_callback(api_client, body).json() == {"result": "duplicate"}
    assert LocmemBillPayBackend.outbox == [bill_purchase.pk]


def test_wrong_amount_is_refunded(bill_purchase, run_commits):
    assert settle_bill(bill_payment(bill_purchase), amount=4_000) == "refunded"
    bill_purchase.refresh_from_db()
    assert bill_purchase.status == "refund_pending" and LocmemBillPayBackend.outbox == []
    refund = bill_payment(bill_purchase, "refund")
    assert refund.amount_tsh == 4_000
    settle_bill(refund)
    bill_purchase.refresh_from_db()
    assert bill_purchase.status == "refunded"


def test_declined_payment_can_be_paid_again(named_client, bill_purchase, run_commits):
    settle_bill(bill_payment(bill_purchase), ok=False)
    bill_purchase.refresh_from_db()
    assert bill_purchase.status == "payment_failed" and LocmemBillPayBackend.outbox == []
    res = named_client.post(
        f"/api/v1/me/bills/purchases/{bill_purchase.pk}/pay/",
        {"provider": "airtel", "payer_phone": PAYER_PHONE}, format="json",
    )
    assert res.status_code == 200 and res.json()["status"] == "awaiting_payment"
    settle_bill(bill_payment(bill_purchase))
    bill_purchase.refresh_from_db()
    assert bill_purchase.status == "delivered"


def test_pay_again_while_pending_is_refused(named_client, bill_purchase):
    res = named_client.post(
        f"/api/v1/me/bills/purchases/{bill_purchase.pk}/pay/",
        {"provider": "mpesa", "payer_phone": PAYER_PHONE}, format="json",
    )
    assert res.status_code == 409 and res.json()["code"] == "payment_pending"


def test_paid_purchase_cannot_be_paid_again(named_client, paid_purchase):
    res = named_client.post(
        f"/api/v1/me/bills/purchases/{paid_purchase.pk}/pay/",
        {"provider": "mpesa", "payer_phone": PAYER_PHONE}, format="json",
    )
    assert res.status_code == 409 and res.json()["code"] == "not_payable"


def test_dawasa_delivery_gives_receipt(named_tenant, run_commits):
    from bills import services

    purchase = services.create_purchase(named_tenant, "dawasa", DAWASA_ACCOUNT, 5_000, "mpesa", PAYER_PHONE)
    settle_bill(bill_payment(purchase))
    purchase.refresh_from_db()
    assert purchase.status == "delivered" and purchase.receipt.startswith("DW-") and purchase.token == ""
