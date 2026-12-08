"""US5: reminders before/after each due date and the landlord overdue notice (research R11)."""
from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from rent import services
from rent.models import ManagementSettings, RentMonth
from rent.services import at_local
from viewings.models import NotificationLog

from .conftest import start_tenancy

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("run_commits")]
K = NotificationLog.Kind


def reminders():
    return list(NotificationLog.objects.filter(kind=K.RENT_REMINDER).order_by("id"))


def notices():
    return list(NotificationLog.objects.filter(kind=K.RENT_OVERDUE).order_by("id"))


@pytest.fixture
def due():
    return timezone.localdate() + timedelta(days=10)


@pytest.fixture
def tenancy(closed_deal, staff, due):
    return start_tenancy(closed_deal, staff, first_due=due)


def run(day):
    return services.process(at_local(day))


def test_one_reminder_at_each_point(tenancy, due, closed_deal):
    for offset in (-3, 0, 3, 7):
        run(due + timedelta(days=offset))
        run(due + timedelta(days=offset))  # a second run on the same day sends nothing
    logs = reminders()
    assert len(logs) == 4
    assert all(log.recipient_role == "tenant" and log.phone == closed_deal.tenant.phone for log in logs)
    assert reminders()[0].body != reminders()[2].body  # before vs late wording
    month = tenancy.months.get(period_index=0)
    assert month.reminders_sent == [-3, 0, 3, 7]


def test_days_between_points_send_nothing(tenancy, due):
    run(due - timedelta(days=5))
    assert reminders() == []
    run(due - timedelta(days=3))
    run(due - timedelta(days=2))
    assert len(reminders()) == 1


def test_catch_up_sends_one_late_reminder(tenancy, due):
    run(due + timedelta(days=7))
    logs = reminders()
    assert len(logs) == 1
    assert "7" in logs[0].body
    assert tenancy.months.get(period_index=0).reminders_sent == [-3, 0, 3, 7]


@pytest.mark.parametrize("status", ["paid", "paid_outside", "cancelled"])
def test_no_reminders_for_closed_months(tenancy, due, status):
    RentMonth.objects.filter(tenancy=tenancy, period_index=0).update(status=status)
    run(due)
    run(due + timedelta(days=7))
    assert reminders() == [] and notices() == []


def test_no_reminders_while_paused_or_after_ending(tenancy, due, staff):
    services.pause(tenancy, staff, "Dispute")
    run(due)
    assert reminders() == []
    services.resume(tenancy, staff, "Sorted")
    services.end_management(tenancy, staff, "Moved out", cancel_open_months=False)
    run(due + timedelta(days=7))
    assert reminders() == [] and notices() == []
    assert tenancy.months.get(period_index=0).status == "open"  # kept open, still payable


def test_overdue_notice_once_to_landlord_without_tenant_phone(tenancy, due, landlord):
    run(due + timedelta(days=6))
    assert notices() == []
    run(due + timedelta(days=7))
    run(due + timedelta(days=8))
    logs = notices()
    assert len(logs) == 1
    assert logs[0].phone == landlord.phone and logs[0].recipient_role == "landlord"
    assert "712345678" not in logs[0].body


def test_overdue_notice_goes_to_caretaker(tenancy, due, landlord):
    landlord.caretaker_phone = "+255788111222"
    landlord.save()
    run(due + timedelta(days=7))
    assert [log.phone for log in notices()] == ["+255788111222"]
    assert notices()[0].recipient_role == "caretaker"


def test_no_notice_when_paid_first(tenancy, due):
    RentMonth.objects.filter(tenancy=tenancy, period_index=0).update(status="paid")
    run(due + timedelta(days=7))
    assert notices() == []


def test_settings_offsets_and_notice_days(tenancy, due):
    ManagementSettings.objects.update_or_create(
        pk=1, defaults={"reminder_offsets": [-1, 2], "landlord_notice_days": 2}
    )
    run(due - timedelta(days=3))
    assert reminders() == []
    run(due - timedelta(days=1))
    run(due + timedelta(days=2))
    assert len(reminders()) == 2
    assert len(notices()) == 1


def test_process_extends_open_ended_schedule(tenancy, due):
    count = tenancy.months.count()
    services.process(timezone.now() + timedelta(days=95))
    assert tenancy.months.count() > count


def test_late_confirmation_sends_only_remaining_points(closed_deal, staff):
    today = timezone.localdate()
    due = today - timedelta(days=5)
    start_tenancy(closed_deal, staff, first_due=due)
    run(today)
    assert reminders() == []
    run(due + timedelta(days=7))
    assert len(reminders()) == 1
    assert len(notices()) == 1


def test_command_runs_with_today_in_debug(tenancy, due, settings, capsys):
    settings.DEBUG = True
    call_command("process_rent", "--today", (due + timedelta(days=7)).isoformat())
    assert len(reminders()) == 1
    assert "reminders" in capsys.readouterr().out


def test_command_refuses_today_without_debug(tenancy, settings):
    from django.core.management import CommandError

    settings.DEBUG = False
    with pytest.raises(CommandError):
        call_command("process_rent", "--today", "2027-01-01")
