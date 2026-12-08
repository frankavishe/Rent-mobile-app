"""US4: staff enrol a closed deal into rent-collection management (research R7, R8)."""
from datetime import date, timedelta

import pytest
from django.utils import timezone

from accounts import otp
from accounts.models import OTPCode
from accounts.sms import LocmemSmsBackend
from deals.models import Deal, LandlordPayoutAccount
from rent import schedule, services
from rent.models import ManagedTenancy, ManagementSettings, RentMonth
from viewings.models import NotificationLog

from .conftest import last_code, start_tenancy

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("run_commits")]

TENANT_DIGITS = "712345678"


def _logs(kind, role=None):
    qs = NotificationLog.objects.filter(kind=kind)
    if role:
        qs = qs.filter(recipient_role=role)
    return list(qs)


def test_refused_for_deal_that_is_not_closed(paid_deal, payout_account, staff):
    with pytest.raises(services.NotEligible):
        services.start_management(paid_deal, staff)


def test_refused_without_payout_account(closed_deal, staff):
    LandlordPayoutAccount.objects.all().delete()
    with pytest.raises(services.NotEligible):
        services.start_management(closed_deal, staff)


def test_refused_when_already_managed(closed_deal, staff):
    services.start_management(closed_deal, staff)
    with pytest.raises(services.NotEligible):
        services.start_management(closed_deal, staff)


def test_eligible_deals(closed_deal, staff):
    assert list(services.eligible_deals()) == [closed_deal]
    services.start_management(closed_deal, staff)
    assert list(services.eligible_deals()) == []


def test_start_snapshots_and_default_first_due(closed_deal, staff):
    ManagementSettings.objects.update_or_create(pk=1, defaults={"fee_percent": 7})
    tenancy = services.start_management(closed_deal, staff)
    assert tenancy.status == ManagedTenancy.Status.PENDING
    assert tenancy.fee_percent == 7
    assert tenancy.rent_tsh == closed_deal.rent_tsh
    assert tenancy.first_due_date == schedule.default_first_due(closed_deal)
    assert tenancy.started_by == staff and tenancy.code_sent_at is not None
    assert not tenancy.months.exists()


def test_staff_first_due_and_end_date(closed_deal, staff):
    first = date(2027, 1, 31)
    tenancy = services.start_management(closed_deal, staff, first_due_date=first, end_date=date(2027, 4, 30))
    assert tenancy.first_due_date == first
    with pytest.raises(services.NotEligible):
        services.start_management(
            Deal.objects.get(pk=closed_deal.pk), staff, first_due_date=first, end_date=date(2026, 1, 1)
        )


def test_code_goes_to_landlord_own_phone_not_caretaker(closed_deal, staff, landlord):
    landlord.caretaker_phone = "+255788111222"
    landlord.save()
    LocmemSmsBackend.outbox.clear()
    tenancy = services.start_management(closed_deal, staff)
    assert [to for to, _ in LocmemSmsBackend.outbox] == [landlord.phone]
    code = OTPCode.objects.get(purpose=OTPCode.Purpose.MANAGEMENT)
    assert code.subject_id == tenancy.pk and code.phone == landlord.phone


def test_code_cannot_log_in_and_login_code_cannot_confirm(closed_deal, staff, landlord):
    tenancy = services.start_management(closed_deal, staff)
    code = last_code(landlord.phone)
    with pytest.raises(otp.OtpError):
        otp.verify_code(landlord.phone, code)
    LocmemSmsBackend.outbox.clear()
    otp.issue_code(landlord.phone)  # a login code
    with pytest.raises(otp.OtpError):
        services.confirm_management(tenancy, last_code(landlord.phone), staff)
    tenancy.refresh_from_db()
    assert tenancy.status == ManagedTenancy.Status.PENDING


def test_wrong_code_refused_and_attempts_lock(closed_deal, staff, landlord, settings):
    tenancy = services.start_management(closed_deal, staff)
    right = last_code(landlord.phone)
    wrong = "000000" if right != "000000" else "111111"
    for _ in range(settings.OTP_MAX_ATTEMPTS):
        with pytest.raises(otp.InvalidCode):
            services.confirm_management(tenancy, wrong, staff)
    with pytest.raises(otp.TooManyAttempts):
        services.confirm_management(tenancy, right, staff)


def test_resend_invalidates_old_code(closed_deal, staff, landlord, settings):
    settings.OTP_RESEND_SECONDS = 0
    tenancy = services.start_management(closed_deal, staff)
    old = last_code(landlord.phone)
    services.resend_code(tenancy, staff)
    new = last_code(landlord.phone)
    if old != new:
        with pytest.raises(otp.InvalidCode):
            services.confirm_management(tenancy, old, staff)
    services.confirm_management(tenancy, new, staff)
    tenancy.refresh_from_db()
    assert tenancy.status == ManagedTenancy.Status.ACTIVE


def test_confirm_activates_and_builds_open_ended_months(closed_deal, staff):
    today = timezone.localdate()
    tenancy = start_tenancy(closed_deal, staff, first_due=today)
    assert tenancy.status == ManagedTenancy.Status.ACTIVE
    assert tenancy.confirmed_by == staff and tenancy.confirmed_at is not None
    months = list(tenancy.months.order_by("period_index"))
    assert [m.due_date for m in months] == [schedule.add_months(today, i) for i in range(3)]
    assert all(m.amount_tsh == closed_deal.rent_tsh and m.status == "open" for m in months)


def test_far_first_due_still_builds_first_months(closed_deal, staff):
    first = timezone.localdate() + timedelta(days=180)
    tenancy = start_tenancy(closed_deal, staff, first_due=first)
    dues = list(tenancy.months.order_by("period_index").values_list("due_date", flat=True))
    assert dues == [schedule.add_months(first, i) for i in range(3)]


def test_end_date_builds_all_months(closed_deal, staff):
    tenancy = start_tenancy(closed_deal, staff, first_due=date(2027, 1, 31), end_date=date(2027, 12, 31))
    dues = list(tenancy.months.order_by("period_index").values_list("due_date", flat=True))
    assert len(dues) == 12
    assert dues[:4] == [date(2027, 1, 31), date(2027, 2, 28), date(2027, 3, 31), date(2027, 4, 30)]


def test_extend_schedules_is_idempotent_and_skips_ended(closed_deal, staff):
    today = timezone.localdate()
    tenancy = start_tenancy(closed_deal, staff, first_due=today)
    assert services.extend_schedules() == 0
    later = timezone.now() + timedelta(days=62)
    added = services.extend_schedules(later)
    assert added >= 2
    assert services.extend_schedules(later) == 0
    services.end_management(tenancy, staff, "Moved out", cancel_open_months=False)
    count = tenancy.months.count()
    services.extend_schedules(timezone.now() + timedelta(days=400))
    assert tenancy.months.count() == count


def test_both_parties_told_without_tenant_phone(closed_deal, staff, landlord):
    start_tenancy(closed_deal, staff, first_due=timezone.localdate())
    tenant_logs = _logs(NotificationLog.Kind.RENT_STARTED, NotificationLog.Role.TENANT)
    landlord_logs = _logs(NotificationLog.Kind.RENT_STARTED, NotificationLog.Role.LANDLORD)
    assert len(tenant_logs) == 1 and tenant_logs[0].phone == closed_deal.tenant.phone
    assert len(landlord_logs) == 1 and landlord_logs[0].phone == landlord.phone
    body = landlord_logs[0].body
    assert "5%" in body
    assert TENANT_DIGITS not in body


def test_later_fee_change_does_not_touch_existing_tenancy(managed_tenancy):
    ManagementSettings.objects.update_or_create(pk=1, defaults={"fee_percent": 9})
    managed_tenancy.refresh_from_db()
    assert managed_tenancy.fee_percent == 5


def test_late_confirmation_prerecords_passed_reminders(closed_deal, staff):
    today = timezone.localdate()
    tenancy = start_tenancy(closed_deal, staff, first_due=today - timedelta(days=5))
    month = tenancy.months.get(period_index=0)
    assert month.reminders_sent == [-3, 0, 3]
    assert month.landlord_notice_sent_at is None
    assert not _logs(NotificationLog.Kind.RENT_REMINDER)


def test_months_have_no_open_slot_before_confirmation(closed_deal, staff):
    services.start_management(closed_deal, staff)
    assert not RentMonth.objects.exists()
