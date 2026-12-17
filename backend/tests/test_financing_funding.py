"""Accepting the lender's plan and the lender funding the deal (US5 scenarios 4–7, FR-023–026)."""
from datetime import timedelta

import pytest
from django.utils import timezone

from accounts.sms import LocmemSmsBackend
from deals import services as deal_services
from deals.models import Deal, DealPayment
from financing import services
from financing.lender import LocmemLenderBackend
from financing.models import FinancingApplication, ReferralCommission
from tests.conftest import PAYER_PHONE, decide, deal_payment, settle_deal, sign_as_tenant_directly

pytestmark = pytest.mark.django_db


@pytest.fixture
def signed_approved(approved_application):
    sign_as_tenant_directly(approved_application.deal)
    approved_application.refresh_from_db()
    return approved_application


def accept(application):
    services.accept_offer(application, application.user)
    application.refresh_from_db()
    return application


def test_accept_requires_signed_lease(approved_application):
    with pytest.raises(services.NotSigned):
        services.accept_offer(approved_application, approved_application.user)
    approved_application.refresh_from_db()
    assert approved_application.status == "approved"
    assert not DealPayment.objects.filter(deal=approved_application.deal).exists()


def test_accept_requires_approved(sent_application):
    sign_as_tenant_directly(sent_application.deal)
    with pytest.raises(services.NotAcceptable):
        services.accept_offer(sent_application, sent_application.user)


def test_accept_refuses_expired_offer(signed_approved):
    Deal.objects.filter(pk=signed_approved.deal_id).update(offer_expires_at=timezone.now() - timedelta(minutes=1))
    with pytest.raises(services.OfferExpired):
        services.accept_offer(signed_approved, signed_approved.user)


def test_accept_refuses_while_a_wallet_payment_is_pending(signed_approved):
    deal_services.start_payment(signed_approved.deal, "mpesa", PAYER_PHONE)
    with pytest.raises(services.PaymentPending):
        services.accept_offer(signed_approved, signed_approved.user)


def test_accept_creates_lender_collect_and_requests_funding(signed_approved, run_commits):
    application = accept(signed_approved)
    assert application.status == "accepted" and application.accepted_at is not None
    payment = application.funding_payment
    assert payment.method == "lender" and payment.status == "pending"
    assert payment.amount_tsh == application.deal.total_tsh
    assert LocmemLenderBackend.funding_requests == [
        (str(application.ref), str(payment.request_id), payment.amount_tsh)
    ]


def test_funding_request_on_commit_only(signed_approved):
    accept(signed_approved)
    assert LocmemLenderBackend.funding_requests == []  # on_commit not run here


def test_funding_request_failure_reverts_to_approved(signed_approved, run_commits):
    LocmemLenderBackend.fail_next = True
    application = accept(signed_approved)
    assert application.status == "approved"
    assert application.funding_payment.status == "failed"


def test_funding_marks_deal_paid_and_records_commission(signed_approved, run_commits):
    application = accept(signed_approved)
    assert settle_deal(application.funding_payment) == "applied"
    application.refresh_from_db()
    deal = application.deal
    deal.refresh_from_db()
    assert deal.status == "paid" and deal.landlord_sign_by is not None
    assert application.status == "funded" and application.funded_at is not None
    commission = ReferralCommission.objects.get(application=application)
    assert commission.status == "owed"
    assert commission.amount_tsh == (deal.total_tsh * 3 + 50) // 100
    assert any("Demo Lender" in text and "Digital Dalali" in text for _, text in LocmemSmsBackend.outbox)
    assert application.user.phone in [p for p, _ in LocmemSmsBackend.outbox]


def test_commission_uses_the_rate_on_the_application(signed_approved, financing_settings, run_commits):
    financing_settings.commission_percent = 7
    financing_settings.save()
    application = accept(signed_approved)
    settle_deal(application.funding_payment)
    commission = ReferralCommission.objects.get(application=application)
    assert commission.amount_tsh == (application.amount_tsh * 3 + 50) // 100


def test_wallet_payment_first_withdraws_and_refunds_late_funding(signed_approved, run_commits):
    deal = signed_approved.deal
    deal_services.start_payment(deal, "mpesa", PAYER_PHONE)
    settle_deal(deal_payment(deal))
    signed_approved.refresh_from_db()
    assert signed_approved.status == "withdrawn"
    with pytest.raises(services.NotAcceptable):
        services.accept_offer(signed_approved, signed_approved.user)


def test_tenant_wallet_replaces_pending_lender_collect(signed_approved, run_commits):
    application = accept(signed_approved)
    lender_collect = application.funding_payment
    deal_services.start_payment(application.deal, "mpesa", PAYER_PHONE)
    settle_deal(deal_payment(application.deal))
    application.refresh_from_db()
    assert application.status == "withdrawn"
    # The lender's money still arrives: it goes back to the lender, never to the tenant.
    settle_deal(lender_collect)
    refund = DealPayment.objects.get(deal=application.deal, direction="refund")
    assert refund.method == "lender" and refund.status == "pending"
    assert not ReferralCommission.objects.exists()


def test_withdraw_closes_pending_lender_collect(signed_approved, run_commits):
    application = accept(signed_approved)
    services.withdraw(application, application.user)
    application.refresh_from_db()
    assert application.status == "withdrawn" and application.closed_at is not None
    application.funding_payment.refresh_from_db()
    assert application.funding_payment.status == "failed"
    with pytest.raises(services.NotWithdrawable):
        services.withdraw(application, application.user)


def test_failed_funding_returns_to_approved(signed_approved, run_commits):
    application = accept(signed_approved)
    settle_deal(application.funding_payment, ok=False)
    services.process()
    application.refresh_from_db()
    assert application.status == "approved"
    application = accept(application)  # may accept again
    assert application.status == "accepted"


def test_wrong_amount_returns_to_approved(signed_approved, run_commits):
    application = accept(signed_approved)
    settle_deal(application.funding_payment, amount=1000)
    assert services.sync(application).status == "approved"


def test_process_expires_undecided_applications(sent_application):
    assert services.process() == 0
    services.process(now=timezone.now() + timedelta(hours=49))
    sent_application.refresh_from_db()
    assert sent_application.status == "expired"


def test_offer_expiry_closes_applications(approved_application, run_commits):
    Deal.objects.filter(pk=approved_application.deal_id).update(offer_expires_at=timezone.now() - timedelta(minutes=1))
    deal_services.process_deadlines()
    approved_application.refresh_from_db()
    assert approved_application.status == "expired"


def test_process_closes_applications_on_expired_deals(approved_application):
    Deal.objects.filter(pk=approved_application.deal_id).update(status="expired")
    services.process()
    approved_application.refresh_from_db()
    assert approved_application.status == "expired"


def test_cancel_after_funding_voids_commission(signed_approved, staff, run_commits):
    application = accept(signed_approved)
    settle_deal(application.funding_payment)
    deal_services.cancel_deal(application.deal, staff, "Landlord withdrew")
    commission = ReferralCommission.objects.get(application=application)
    assert commission.status == "voided" and commission.voided_at is not None
    refund = DealPayment.objects.get(deal=application.deal, direction="refund")
    assert refund.method == "lender" and refund.amount_tsh == application.amount_tsh


def test_landlord_window_cancellation_refunds_lender(signed_approved, run_commits):
    application = accept(signed_approved)
    settle_deal(application.funding_payment)
    deal_services.process_deadlines(now=timezone.now() + timedelta(days=60))
    deal = Deal.objects.get(pk=application.deal_id)
    assert deal.status == "cancelled"
    assert DealPayment.objects.get(deal=deal, direction="refund").method == "lender"
    assert ReferralCommission.objects.get(application=application).status == "voided"


def test_reapply_after_decline(sent_application):
    decide(sent_application, "declined")
    from tests.conftest import apply_for_financing

    second = apply_for_financing(sent_application.deal)
    assert second.pk != sent_application.pk
    assert FinancingApplication.objects.filter(deal=sent_application.deal).count() == 2
