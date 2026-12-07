"""US1: paying the offer total by wallet or bank transfer (deals research R2/R3/R8)."""
import re
from datetime import timedelta

import pytest
from django.utils import timezone

from accounts.sms import LocmemSmsBackend
from deals import services
from deals.bank import LocmemBankTransferBackend
from deals.models import Deal, DealPayment
from deposits.gateway import LocmemMobileMoneyBackend
from deposits.models import RentCredit

from .conftest import PAYER_PHONE, deal_payment, post_callback, settle_deal

pytestmark = pytest.mark.usefixtures("run_commits")


def pay(client, deal, method="mpesa", phone=PAYER_PHONE):
    return client.post(f"/api/v1/me/deals/{deal.pk}/pay/", {"method": method, "payer_phone": phone}, format="json")


@pytest.mark.django_db
def test_pay_before_signing_refused(named_client, offered_deal):
    res = pay(named_client, offered_deal)
    assert res.status_code == 409
    assert res.json()["code"] == "not_signed"


@pytest.mark.django_db
def test_wallet_payment_flow(named_client, signed_by_tenant):
    deal = signed_by_tenant
    res = pay(named_client, deal)
    assert res.status_code == 202, res.content
    body = res.json()
    assert body["payment"]["status"] == "pending"
    assert body["payment"]["payer_phone_masked"].endswith("456")
    direction, attempt = LocmemMobileMoneyBackend.outbox[-1]
    assert direction == "collect" and attempt.amount_tsh == deal.total_tsh

    assert settle_deal(deal_payment(deal)) == "applied"
    deal.refresh_from_db()
    assert deal.status == "paid"
    assert timedelta(days=3) - (deal.landlord_sign_by - deal.paid_at) == timedelta(0)
    assert RentCredit.objects.get().used_at is not None
    assert any(deal.reference in body for _, body in LocmemSmsBackend.outbox)
    res = named_client.get("/api/v1/me/deposits/")
    assert res.json()["credit_total_tsh"] == 0


@pytest.mark.django_db
def test_declined_payment_can_be_retried(named_client, signed_by_tenant):
    pay(named_client, signed_by_tenant)
    settle_deal(deal_payment(signed_by_tenant), ok=False)
    signed_by_tenant.refresh_from_db()
    assert signed_by_tenant.status == "tenant_signed"
    assert RentCredit.objects.get().used_at is None
    assert pay(named_client, signed_by_tenant).status_code == 202


@pytest.mark.django_db
def test_second_pay_while_pending_refused(named_client, signed_by_tenant):
    pay(named_client, signed_by_tenant)
    res = pay(named_client, signed_by_tenant)
    assert res.status_code == 409
    assert res.json()["code"] == "payment_in_progress"


@pytest.mark.django_db
def test_gateway_outage(named_client, signed_by_tenant):
    LocmemMobileMoneyBackend.fail_next = True
    res = pay(named_client, signed_by_tenant)
    assert res.status_code == 503
    assert res.json()["code"] == "payment_unavailable"
    assert not DealPayment.objects.exists()


@pytest.mark.django_db
def test_invalid_method_and_phone(named_client, signed_by_tenant):
    assert pay(named_client, signed_by_tenant, method="paypal").json()["code"] == "invalid_provider"
    assert pay(named_client, signed_by_tenant, phone="12").json()["code"] == "invalid_phone"


@pytest.mark.django_db
def test_bank_transfer(named_client, signed_by_tenant):
    res = pay(named_client, signed_by_tenant, method="bank", phone="")
    assert res.status_code == 202, res.content
    bank = res.json()["payment"]["bank"]
    assert re.fullmatch(rf"DD-{signed_by_tenant.pk}-[0-9A-F]{{4}}", bank["reference"])
    assert bank["account_name"] == "Digital Dalali Ltd"
    assert len(LocmemBankTransferBackend.outbox) == 1
    settle_deal(deal_payment(signed_by_tenant))
    signed_by_tenant.refresh_from_db()
    assert signed_by_tenant.status == "paid"


@pytest.mark.django_db
def test_bank_pending_can_be_replaced_by_wallet(named_client, signed_by_tenant):
    pay(named_client, signed_by_tenant, method="bank", phone="")
    bank_payment = deal_payment(signed_by_tenant)
    assert pay(named_client, signed_by_tenant).status_code == 202
    bank_payment.refresh_from_db()
    assert bank_payment.status == "failed"
    # The bank money still arrives later: refunded, never applied twice.
    settle_deal(bank_payment)
    assert DealPayment.objects.filter(direction="refund", amount_tsh=bank_payment.amount_tsh).exists()


@pytest.mark.django_db
def test_duplicate_callback(api_client, named_client, signed_by_tenant):
    pay(named_client, signed_by_tenant)
    payment = deal_payment(signed_by_tenant)
    payload = {"request_id": str(payment.request_id), "status": "succeeded", "amount_tsh": payment.amount_tsh}
    assert post_callback(api_client, payload).json() == {"result": "applied"}
    assert post_callback(api_client, payload).json() == {"result": "duplicate"}
    payment.refresh_from_db()
    assert payment.duplicate_results == 1
    assert Deal.objects.get(pk=signed_by_tenant.pk).status == "paid"


@pytest.mark.django_db
def test_amount_mismatch_is_refunded(named_client, signed_by_tenant):
    pay(named_client, signed_by_tenant)
    settle_deal(deal_payment(signed_by_tenant), amount=1000)
    signed_by_tenant.refresh_from_db()
    assert signed_by_tenant.status == "tenant_signed"
    refund = deal_payment(signed_by_tenant, "refund")
    assert refund.amount_tsh == 1000
    assert LocmemMobileMoneyBackend.outbox[-1][0] == "refund"


@pytest.mark.django_db
def test_late_success_after_expiry_is_refunded(named_client, signed_by_tenant):
    pay(named_client, signed_by_tenant)
    payment = deal_payment(signed_by_tenant)
    services.process_deadlines(now=signed_by_tenant.offer_expires_at + timedelta(minutes=1))
    signed_by_tenant.refresh_from_db()
    assert signed_by_tenant.status == "expired"
    assert settle_deal(payment) == "applied"
    signed_by_tenant.refresh_from_db()
    assert signed_by_tenant.status == "expired"
    assert deal_payment(signed_by_tenant, "refund").amount_tsh == payment.amount_tsh


@pytest.mark.django_db
def test_expired_offer_refused(named_client, signed_by_tenant):
    Deal.objects.filter(pk=signed_by_tenant.pk).update(offer_expires_at=timezone.now() - timedelta(minutes=1))
    res = pay(named_client, signed_by_tenant)
    assert res.json()["code"] == "offer_expired"
