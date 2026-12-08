"""US4 + US6: staff start, confirm and run managed tenancies in the admin (research R8, R12)."""
from datetime import timedelta

import pytest
from django.contrib.messages import get_messages
from django.utils import timezone

from deals.models import LandlordPayoutAccount
from rent import services
from rent.models import ManagedTenancy, RentMonth, RentPayment
from rent.services import at_local
from viewings.models import NotificationLog

from .conftest import PAYER_PHONE, last_code, open_month, rent_payment, rent_payout_attempt, settle_rent

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("run_commits")]

TEN = "/admin/rent/managedtenancy/"
MONTHS = "/admin/rent/rentmonth/"


@pytest.fixture
def staff_client(client, staff):
    client.force_login(staff)
    return client


def texts(res):
    return [str(m) for m in get_messages(res.wsgi_request)]


# --- US4 -------------------------------------------------------------------------------------------


def test_start_form_lists_only_eligible_deals(staff_client, closed_deal, staff):
    page = staff_client.get(f"{TEN}start/").content.decode()
    assert closed_deal.reference in page
    LandlordPayoutAccount.objects.all().delete()
    assert closed_deal.reference not in staff_client.get(f"{TEN}start/").content.decode()


def test_add_redirects_to_start(staff_client):
    res = staff_client.get(f"{TEN}add/")
    assert res.status_code == 302 and res["Location"].endswith(f"{TEN}start/")


def test_start_then_confirm(staff_client, closed_deal, landlord):
    res = staff_client.post(f"{TEN}start/", {"deal": closed_deal.pk, "first_due_date": "", "end_date": ""})
    tenancy = ManagedTenancy.objects.get()
    assert res.status_code == 302 and res["Location"].endswith(f"{TEN}{tenancy.pk}/confirm/")
    res = staff_client.post(f"{TEN}{tenancy.pk}/confirm/", {"step": "code", "code": "000000"}, follow=True)
    tenancy.refresh_from_db()
    if last_code(landlord.phone) != "000000":
        assert tenancy.status == "pending_confirmation"
        assert any("not right" in m for m in texts(res))
    staff_client.post(f"{TEN}{tenancy.pk}/confirm/", {"step": "code", "code": last_code(landlord.phone)})
    tenancy.refresh_from_db()
    assert tenancy.status == "active" and tenancy.months.exists()


def test_resend_from_confirm_page(staff_client, closed_deal, staff, settings):
    settings.OTP_RESEND_SECONDS = 0
    tenancy = services.start_management(closed_deal, staff)
    res = staff_client.post(f"{TEN}{tenancy.pk}/confirm/", {"step": "resend"}, follow=True)
    assert any("new code" in m for m in texts(res))


def test_tenancy_pages_render(staff_client, managed_tenancy):
    assert staff_client.get(TEN).status_code == 200
    assert staff_client.get(f"{TEN}{managed_tenancy.pk}/change/").status_code == 200
    assert staff_client.get(MONTHS).status_code == 200
    assert staff_client.get("/admin/rent/rentpayment/").status_code == 200
    assert staff_client.get("/admin/rent/rentpayoutattempt/").status_code == 200
    assert staff_client.get("/admin/rent/managementsettings/").status_code == 200


# --- US6 -------------------------------------------------------------------------------------------


def test_overdue_filter(staff_client, managed_tenancy):
    month = open_month(managed_tenancy)
    RentMonth.objects.filter(pk=month.pk).update(due_date=timezone.localdate() - timedelta(days=9))
    html = staff_client.get(f"{MONTHS}?overdue=yes").content.decode()
    assert "9" in html
    res = staff_client.get(f"{MONTHS}?overdue=yes")
    assert list(res.context["cl"].queryset) == [month]


def test_record_outside_needs_note(staff_client, managed_tenancy, staff):
    month = open_month(managed_tenancy)
    staff_client.post(MONTHS, {"action": "action_record_outside", "_selected_action": [month.pk], "apply": "1", "note": ""})
    month.refresh_from_db()
    assert month.status == "open"
    staff_client.post(MONTHS, {
        "action": "action_record_outside", "_selected_action": [month.pk], "apply": "1", "note": "Cash to landlord",
    })
    month.refresh_from_db()
    assert month.status == "paid_outside" and month.method == "outside"
    assert month.outside_by == staff and month.paid_at is not None and month.outside_note == "Cash to landlord"
    assert month.fee_tsh is None and not hasattr_payout(month)
    services.process(at_local(month.due_date + timedelta(days=7)))
    assert not NotificationLog.objects.filter(kind=NotificationLog.Kind.RENT_REMINDER).exists()


def hasattr_payout(month):
    from rent.models import RentPayout

    return RentPayout.objects.filter(month=month).exists()


def test_pause_and_resume(staff_client, managed_tenancy, staff):
    staff_client.post(TEN, {"action": "action_pause", "_selected_action": [managed_tenancy.pk], "apply": "1", "reason": ""})
    managed_tenancy.refresh_from_db()
    assert managed_tenancy.status == "active"
    staff_client.post(TEN, {"action": "action_pause", "_selected_action": [managed_tenancy.pk], "apply": "1", "reason": "Dispute"})
    managed_tenancy.refresh_from_db()
    assert managed_tenancy.status == "paused" and managed_tenancy.paused_by == staff
    assert managed_tenancy.pause_reason == "Dispute"
    assert NotificationLog.objects.filter(kind=NotificationLog.Kind.RENT_PAUSED).count() == 1
    with pytest.raises(services.ManagementPaused):
        services.start_payment(open_month(managed_tenancy), managed_tenancy.deal.tenant, "mpesa", PAYER_PHONE)
    staff_client.post(TEN, {"action": "action_resume", "_selected_action": [managed_tenancy.pk], "apply": "1", "reason": "Sorted"})
    managed_tenancy.refresh_from_db()
    assert managed_tenancy.status == "active" and managed_tenancy.resumed_by == staff
    assert NotificationLog.objects.filter(kind=NotificationLog.Kind.RENT_RESUMED).count() == 1


@pytest.mark.parametrize("cancel", [True, False])
def test_end(staff_client, managed_tenancy, staff, cancel):
    data = {"action": "action_end", "_selected_action": [managed_tenancy.pk], "apply": "1", "reason": "Moved out"}
    if cancel:
        data["cancel_open_months"] = "on"
    staff_client.post(TEN, data)
    managed_tenancy.refresh_from_db()
    assert managed_tenancy.status == "ended" and managed_tenancy.ended_by == staff
    statuses = set(managed_tenancy.months.values_list("status", flat=True))
    assert statuses == ({"cancelled"} if cancel else {"open"})
    logs = NotificationLog.objects.filter(kind=NotificationLog.Kind.RENT_ENDED)
    assert {log.recipient_role for log in logs} == {"tenant", "landlord"}
    count = managed_tenancy.months.count()
    services.process(timezone.now() + timedelta(days=120))
    assert managed_tenancy.months.count() == count
    assert not NotificationLog.objects.filter(kind=NotificationLog.Kind.RENT_REMINDER).exists()


def _paid(managed_tenancy):
    month = open_month(managed_tenancy)
    services.start_payment(month, managed_tenancy.deal.tenant, "mpesa", PAYER_PHONE)
    settle_rent(rent_payment(month))
    month.refresh_from_db()
    return month


def test_retry_payout_action(staff_client, managed_tenancy):
    month = _paid(managed_tenancy)
    services.apply_result(rent_payout_attempt(month).request_id, False, error="Wallet closed")
    staff_client.post(MONTHS, {"action": "action_retry_payout", "_selected_action": [month.pk]})
    assert month.payout.attempts.count() == 2
    services.apply_result(rent_payout_attempt(month).request_id, True)
    res = staff_client.post(MONTHS, {"action": "action_retry_payout", "_selected_action": [month.pk]}, follow=True)
    assert month.payout.attempts.count() == 2
    assert any("retried" in m for m in texts(res))


def test_payout_needs_details_filter(staff_client, managed_tenancy):
    LandlordPayoutAccount.objects.all().delete()
    month = _paid(managed_tenancy)
    res = staff_client.get(f"{MONTHS}?payout=needs_details")
    assert list(res.context["cl"].queryset) == [month]


def test_retry_refund_action(staff_client, managed_tenancy):
    from deposits.gateway import LocmemMobileMoneyBackend

    month = open_month(managed_tenancy)
    services.start_payment(month, managed_tenancy.deal.tenant, "mpesa", PAYER_PHONE)
    LocmemMobileMoneyBackend.fail_next = True
    settle_rent(rent_payment(month), amount=900)
    failed = rent_payment(month, "refund")
    assert failed.status == "failed"
    staff_client.post("/admin/rent/rentpayment/", {"action": "action_retry_refund", "_selected_action": [failed.pk]})
    assert RentPayment.objects.filter(direction="refund", status="pending").count() == 1


def test_simulate_only_with_console_backend(staff_client, managed_tenancy, settings):
    services.start_payment(open_month(managed_tenancy), managed_tenancy.deal.tenant, "mpesa", PAYER_PHONE)
    page = staff_client.get("/admin/rent/rentpayment/").content.decode()
    assert "action_simulate_approve" not in page
    settings.MOBILE_MONEY_BACKEND = "deposits.gateway.ConsoleMobileMoneyBackend"
    page = staff_client.get("/admin/rent/rentpayment/").content.decode()
    assert "action_simulate_approve" in page
