"""The deals side of rent-split financing: the ``lender`` collect and the deals signals (R7)."""
from datetime import timedelta

import pytest
from django.utils import timezone

from deals import services
from deals.models import DealPayment
from deals.serializers import DealSerializer, DealSummarySerializer
from deals.signals import deal_ended, deal_paid
from deposits.gateway import LocmemMobileMoneyBackend
from tests.conftest import LENDER_NAME, PAYER_PHONE, deal_payment, settle_deal

pytestmark = pytest.mark.django_db


@pytest.fixture
def received():
    events = []

    def on_paid(sender, deal, payment, **kwargs):
        events.append(("paid", deal.pk, payment.pk if payment else None))

    def on_ended(sender, deal, status, **kwargs):
        events.append(("ended", deal.pk, status))

    deal_paid.connect(on_paid, dispatch_uid="test-paid")
    deal_ended.connect(on_ended, dispatch_uid="test-ended")
    yield events
    deal_paid.disconnect(dispatch_uid="test-paid")
    deal_ended.disconnect(dispatch_uid="test-ended")


def deal_gateway_calls():
    """Mobile-money requests made for deal payments (the booking deposit is in the outbox too)."""
    return [item for item in LocmemMobileMoneyBackend.outbox if isinstance(item[1], DealPayment)]


def lender_funded(deal):
    payment = services.start_lender_funding(deal, LENDER_NAME)
    assert settle_deal(payment) == "applied"
    deal.refresh_from_db()
    return deal, payment


def test_start_lender_funding_requires_tenant_signed(offered_deal):
    with pytest.raises(services.NotSigned):
        services.start_lender_funding(offered_deal, LENDER_NAME)


def test_start_lender_funding_refuses_expired_offer(signed_by_tenant):
    type(signed_by_tenant).objects.filter(pk=signed_by_tenant.pk).update(
        offer_expires_at=timezone.now() - timedelta(minutes=1)
    )
    with pytest.raises(services.OfferExpired):
        services.start_lender_funding(signed_by_tenant, LENDER_NAME)


def test_lender_collect_has_no_phone_and_no_gateway_call(signed_by_tenant):
    payment = services.start_lender_funding(signed_by_tenant, LENDER_NAME)
    assert payment.method == "lender" and payment.direction == "collect"
    assert payment.payer_phone == "" and payment.payer_name == LENDER_NAME
    assert payment.amount_tsh == signed_by_tenant.total_tsh
    assert deal_gateway_calls() == []


def test_tenant_cannot_start_a_lender_payment(signed_by_tenant):
    with pytest.raises(services.InvalidProvider):
        services.start_payment(signed_by_tenant, "lender", PAYER_PHONE)


def test_pending_lender_collect_is_replaceable_at_once(signed_by_tenant):
    first = services.start_lender_funding(signed_by_tenant, LENDER_NAME)
    services.start_payment(signed_by_tenant, "mpesa", PAYER_PHONE)
    first.refresh_from_db()
    assert first.status == "failed" and first.error.startswith(services.CLOSED_PREFIX)


def test_young_wallet_collect_blocks_lender(signed_by_tenant):
    services.start_payment(signed_by_tenant, "mpesa", PAYER_PHONE)
    with pytest.raises(services.PaymentInProgress):
        services.start_lender_funding(signed_by_tenant, LENDER_NAME)


def test_exact_lender_funding_pays_the_deal_and_sends_deal_paid(signed_by_tenant, run_commits, received):
    deal, payment = lender_funded(signed_by_tenant)
    assert deal.status == "paid" and deal.landlord_sign_by is not None
    assert ("paid", deal.pk, payment.pk) in received


def test_wallet_payment_sends_deal_paid_with_its_collect(signed_by_tenant, run_commits, received):
    services.start_payment(signed_by_tenant, "mpesa", PAYER_PHONE)
    collect = deal_payment(signed_by_tenant)
    settle_deal(collect)
    assert ("paid", signed_by_tenant.pk, collect.pk) in received


@pytest.mark.parametrize("case", ["wrong_amount", "late", "already_paid", "cancelled"])
def test_unusable_lender_funding_is_refunded_to_the_lender(signed_by_tenant, case, staff, run_commits):
    payment = services.start_lender_funding(signed_by_tenant, LENDER_NAME)
    if case == "wrong_amount":
        settle_deal(payment, amount=payment.amount_tsh - 1)
    elif case == "late":
        services.start_payment(signed_by_tenant, "bank")  # closes the lender collect
        settle_deal(payment)
    elif case == "already_paid":
        # Tenant pays by bank first; the lender's confirmation then arrives after the close.
        services.start_payment(signed_by_tenant, "bank")
        settle_deal(deal_payment(signed_by_tenant))
        settle_deal(payment)
    else:
        services.cancel_deal(signed_by_tenant, staff, "Tenant changed their mind")
        settle_deal(payment)
    refund = DealPayment.objects.get(deal=signed_by_tenant, direction="refund")
    assert refund.method == "lender" and refund.payer_name == LENDER_NAME
    assert refund.status == "pending"  # staff record the return; never through the gateway
    assert deal_gateway_calls() == []
    signed_by_tenant.refresh_from_db()
    expected = {"already_paid": "paid", "cancelled": "cancelled"}.get(case, "tenant_signed")
    assert signed_by_tenant.status == expected


def test_mark_refunded_manually_accepts_lender_refunds(signed_by_tenant, staff):
    payment = services.start_lender_funding(signed_by_tenant, LENDER_NAME)
    settle_deal(payment, amount=1000)
    refund = DealPayment.objects.get(deal=signed_by_tenant, direction="refund")
    with pytest.raises(services.DealActionRefused):
        services.retry_refund(refund, staff)
    services.mark_refunded_manually(refund, staff, "LN-RET-1")
    refund.refresh_from_db()
    assert refund.status == "manual" and refund.provider_ref == "LN-RET-1"


def test_cancel_after_lender_funding_refunds_the_lender(signed_by_tenant, staff, run_commits, received):
    deal, payment = lender_funded(signed_by_tenant)
    services.cancel_deal(deal, staff, "Landlord withdrew")
    refund = DealPayment.objects.get(deal=deal, direction="refund")
    assert refund.method == "lender" and refund.amount_tsh == payment.amount_tsh
    assert refund.payer_phone == "" and refund.status == "pending"
    assert ("ended", deal.pk, "cancelled") in received
    data = DealSerializer(deal).data
    assert data["refund"] is None  # nothing to refund to the tenant


def test_deal_ended_on_offer_expiry(offered_deal, run_commits, received):
    type(offered_deal).objects.filter(pk=offered_deal.pk).update(
        offer_expires_at=timezone.now() - timedelta(minutes=1)
    )
    services.process_deadlines()
    assert ("ended", offered_deal.pk, "expired") in received


def test_serializers_show_funding_source(signed_by_tenant, paid_deal):
    data = DealSerializer(paid_deal).data
    assert data["funded_by"] == "tenant" and data["lender_name"] == ""
    assert DealSummarySerializer(paid_deal).data["funded_by"] == "tenant"


def test_serializers_show_lender_funding(signed_by_tenant):
    deal, _ = lender_funded(signed_by_tenant)
    data = DealSerializer(deal).data
    assert data["funded_by"] == "lender" and data["lender_name"] == LENDER_NAME
    assert data["payment"]["method"] == "lender"


def test_unpaid_deal_has_no_funding_source(offered_deal):
    data = DealSerializer(offered_deal).data
    assert data["funded_by"] is None and data["lender_name"] == ""
