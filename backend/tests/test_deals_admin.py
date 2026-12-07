"""US5: staff run deals in the Django admin (deals research R13)."""
from datetime import timedelta

import pytest
from django.contrib.messages import get_messages
from django.utils import timezone

from deals.models import Deal, DealPayment, DealSettings, LeaseSignature, PayoutAttempt
from deals import services

from .conftest import LANDLORD_NIDA, TENANT_NIDA, deal_payment, last_code, register_nida, settle_deal, sign_as_landlord

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("run_commits")]

DEALS = "/admin/deals/deal/"


@pytest.fixture
def staff_client(client, staff):
    client.force_login(staff)
    return client


def texts(res):
    return [str(m) for m in get_messages(res.wsgi_request)]


def test_issue_offer_view(staff_client, requested_deal):
    url = f"{DEALS}{requested_deal.pk}/offer/"
    page = staff_client.get(url)
    assert page.status_code == 200 and b"Issue offer" in page.content
    bad = staff_client.post(url, {"move_in_date": "2027-01-01", "advance_months": 13, "rent_tsh": 150000})
    assert bad.status_code == 200
    requested_deal.refresh_from_db()
    assert requested_deal.status == "requested"
    res = staff_client.post(url, {"move_in_date": "2027-01-01", "advance_months": 3, "rent_tsh": 150000}, follow=True)
    requested_deal.refresh_from_db()
    assert requested_deal.status == "offered" and requested_deal.advance_months == 3
    assert requested_deal.offered_by is not None
    assert any("Offer issued" in t for t in texts(res))


def test_commission_change_applies_to_new_offers_only(staff_client, offered_deal, requested_deal):
    total = offered_deal.total_tsh
    DealSettings.objects.filter(pk=1).update(commission_mode="flat", commission_flat_tsh=20_000)
    offered_deal.refresh_from_db()
    assert offered_deal.total_tsh == total


def test_landlord_signature_view(staff_client, staff, paid_deal, landlord, payout_account):
    url = f"{DEALS}{paid_deal.pk}/landlord-sign/"
    register_nida(LANDLORD_NIDA, landlord.full_name)
    res = staff_client.post(url, {"step": "nida", "nida_number": LANDLORD_NIDA}, follow=True)
    assert any("NIDA verified" in t for t in texts(res))
    res = staff_client.post(url, {"step": "code", "code": last_code(landlord.phone)}, follow=True)
    paid_deal.refresh_from_db()
    assert paid_deal.status == "closed"
    assert LeaseSignature.objects.get(role="landlord").assisted_by == staff
    change = staff_client.get(f"{DEALS}{paid_deal.pk}/change/")
    assert change.status_code == 200
    html = change.content.decode()
    assert LANDLORD_NIDA not in html and "•••• 0456" in html


def test_wrong_landlord_code_shows_error(staff_client, paid_deal, landlord):
    url = f"{DEALS}{paid_deal.pk}/landlord-sign/"
    register_nida(LANDLORD_NIDA, landlord.full_name)
    staff_client.post(url, {"step": "nida", "nida_number": LANDLORD_NIDA})
    res = staff_client.post(url, {"step": "code", "code": "000000"}, follow=True)
    assert any("not right" in t for t in texts(res))


def test_cancel_action_needs_reason_and_refunds(staff_client, staff, paid_deal):
    staff_client.post(DEALS, {"action": "action_cancel", "_selected_action": [paid_deal.pk]})
    paid_deal.refresh_from_db()
    assert paid_deal.status == "paid"  # reason form shown, nothing applied
    staff_client.post(DEALS, {"action": "action_cancel", "_selected_action": [paid_deal.pk], "apply": "1",
                              "reason": "Landlord sold the house"}, follow=True)
    paid_deal.refresh_from_db()
    assert paid_deal.status == "cancelled" and paid_deal.cancelled_by == staff
    assert paid_deal.cancel_reason == "Landlord sold the house"
    assert deal_payment(paid_deal, "refund").amount_tsh == paid_deal.total_tsh


def test_cancel_refused_with_pending_payout(staff_client, staff, paid_deal, payout_account):
    sign_as_landlord(paid_deal, staff)
    res = staff_client.post(DEALS, {"action": "action_cancel", "_selected_action": [paid_deal.pk], "apply": "1",
                                    "reason": "x"}, follow=True)
    assert any("payout has been sent" in t for t in texts(res))


def test_retry_payout_action(staff_client, staff, paid_deal, payout_account):
    sign_as_landlord(paid_deal, staff)
    attempt = PayoutAttempt.objects.get()
    services.apply_result(attempt.request_id, False, error="closed")
    staff_client.post("/admin/deals/payoutattempt/", {"action": "action_retry", "_selected_action": [attempt.pk]})
    assert PayoutAttempt.objects.count() == 2


def test_mark_bank_refund_manually_requires_reference(staff_client, staff, signed_by_tenant):
    services.start_payment(signed_by_tenant, "bank")
    settle_deal(deal_payment(signed_by_tenant))
    services.cancel_deal(Deal.objects.get(pk=signed_by_tenant.pk), staff, "Tenant changed mind")
    refund = deal_payment(signed_by_tenant, "refund")
    assert refund.method == "bank" and refund.status == "pending"
    url = "/admin/deals/dealpayment/"
    staff_client.post(url, {"action": "action_mark_refunded", "_selected_action": [refund.pk], "apply": "1", "reason": ""})
    refund.refresh_from_db()
    assert refund.status == "pending"
    staff_client.post(url, {"action": "action_mark_refunded", "_selected_action": [refund.pk], "apply": "1",
                            "reason": "CRDB-TRX-889"})
    refund.refresh_from_db()
    assert refund.status == "manual" and refund.provider_ref == "CRDB-TRX-889"


def test_simulate_actions_hidden_with_locmem_backends(staff_client):
    page = staff_client.get("/admin/deals/dealpayment/").content.decode()
    assert "action_simulate_approve" not in page
    page = staff_client.get("/admin/deals/payoutattempt/").content.decode()
    assert "action_simulate_approve" not in page


def test_admin_pages_render(staff_client, paid_deal, landlord, payout_account):
    for url in [DEALS, f"{DEALS}{paid_deal.pk}/change/", "/admin/deals/dealpayment/",
                "/admin/deals/payoutattempt/", "/admin/deals/dealsettings/",
                f"/admin/listings/landlord/{landlord.pk}/change/"]:
        res = staff_client.get(url, follow=True)
        assert res.status_code == 200, url
