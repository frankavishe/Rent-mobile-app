"""US6: staff track financing applications and referral commissions in the admin (FR-026/028)."""
import pytest
from django.contrib.messages import get_messages

from deals import services as deal_services
from financing import services
from financing.models import ReferralCommission
from tests.conftest import settle_deal, sign_as_tenant_directly

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("run_commits")]

APPS = "/admin/financing/financingapplication/"
COMMISSIONS = "/admin/financing/referralcommission/"


@pytest.fixture
def staff_client(client, staff):
    client.force_login(staff)
    return client


@pytest.fixture
def commission(approved_application):
    sign_as_tenant_directly(approved_application.deal)
    services.accept_offer(approved_application, approved_application.user)
    approved_application.refresh_from_db()
    settle_deal(approved_application.funding_payment)
    return ReferralCommission.objects.get(application=approved_application)


def texts(res):
    return [str(m) for m in get_messages(res.wsgi_request)]


def act(client, commission, **extra):
    return client.post(
        COMMISSIONS, {"action": "action_mark_received", "_selected_action": [commission.pk], **extra}, follow=True
    )


@pytest.mark.parametrize("query", ["", "?status__exact=sent", "?status__exact=funded", "?q=LN"])
def test_application_changelist_and_filters(staff_client, sent_application, query):
    res = staff_client.get(APPS + query)
    assert res.status_code == 200


def test_status_filter(staff_client, sent_application, commission):
    res = staff_client.get(APPS + "?status__exact=funded")
    assert str(commission.application.deal) in res.content.decode()
    res = staff_client.get(APPS + "?status__exact=declined")
    assert "0 financing applications" in res.content.decode()


def test_consent_record_visible_read_only(staff_client, sent_application):
    res = staff_client.get(f"{APPS}{sent_application.pk}/change/")
    page = res.content.decode()
    assert res.status_code == 200
    assert sent_application.consent_text[:40] in page
    assert 'name="consent_text"' not in page  # read-only


def test_mark_received_requires_reference(staff_client, commission, staff):
    res = act(staff_client, commission)
    assert "Mark received" in res.content.decode()  # the reference form
    act(staff_client, commission, apply="1", reason="")
    commission.refresh_from_db()
    assert commission.status == "owed"
    res = act(staff_client, commission, apply="1", reason="LN-PAY-77")
    commission.refresh_from_db()
    assert commission.status == "received" and commission.received_reference == "LN-PAY-77"
    assert commission.received_by == staff and commission.received_at is not None
    assert any("marked received" in t for t in texts(res))


def test_mark_received_refused_for_voided(staff_client, commission, staff):
    deal_services.cancel_deal(commission.application.deal, staff, "Landlord withdrew")
    commission.refresh_from_db()
    assert commission.status == "voided"
    res = act(staff_client, commission, apply="1", reason="LN-PAY-77")
    commission.refresh_from_db()
    assert commission.status == "voided"
    assert any("Only owed" in t for t in texts(res))
    with pytest.raises(services.FinancingActionRefused):
        services.mark_commission_received(commission, staff, "X")


def test_rate_snapshot_unaffected_by_settings_change(commission, financing_settings, staff_client):
    amount = commission.amount_tsh
    financing_settings.commission_percent = 9
    financing_settings.save()
    commission.refresh_from_db()
    assert commission.amount_tsh == amount and commission.application.commission_percent == 3
    assert staff_client.get("/admin/financing/financingsettings/1/change/").status_code == 200


def test_lender_refund_mark_refunded_in_deal_payments(staff_client, commission, staff):
    deal_services.cancel_deal(commission.application.deal, staff, "Landlord withdrew")
    refund = commission.application.deal.payments.get(direction="refund")
    staff_client.post(
        "/admin/deals/dealpayment/",
        {"action": "action_mark_refunded", "_selected_action": [refund.pk], "apply": "1", "reason": "LN-RET-9"},
        follow=True,
    )
    refund.refresh_from_db()
    assert refund.status == "manual" and refund.provider_ref == "LN-RET-9"
