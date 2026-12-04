"""US3: one reminder per booking (research R5)."""
from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from accounts.sms import LocmemSmsBackend
from tests.conftest import local_at
from viewings import services
from viewings.models import NotificationLog, ViewingBooking

pytestmark = pytest.mark.django_db


def make_booking(tenant, listing, start, status=ViewingBooking.Status.CONFIRMED):
    return ViewingBooking.objects.create(
        tenant=tenant, listing=listing, starts_at=start, ends_at=start + timedelta(minutes=30), status=status
    )


def test_one_reminder_with_map_link_on_the_day(named_tenant, bookable_listing):
    start = local_at(1, 10)
    booking = make_booking(named_tenant, bookable_listing, start)
    now = start - timedelta(minutes=90)
    assert services.send_due_reminders(now) == 1
    assert services.send_due_reminders(now + timedelta(minutes=5)) == 0
    assert len(LocmemSmsBackend.outbox) == 1
    phone, text = LocmemSmsBackend.outbox[0]
    assert phone == named_tenant.phone
    assert "Kumbusho" in text
    assert "openstreetmap.org/?mlat=-6.776543&mlon=39.224987" in text
    booking.refresh_from_db()
    assert booking.reminder_sent_at == now
    assert NotificationLog.objects.get().kind == "reminder"


def test_no_reminder_too_early_cancelled_or_started(named_tenant, bookable_listing, make_listing):
    start = local_at(1, 10)
    make_booking(named_tenant, bookable_listing, start)
    make_booking(named_tenant, make_listing(title="B"), start, ViewingBooking.Status.CANCELLED_TENANT)
    assert services.send_due_reminders(start - timedelta(hours=5)) == 0
    assert services.send_due_reminders(start + timedelta(minutes=1)) == 0
    assert LocmemSmsBackend.outbox == []


def test_no_map_link_when_viewing_is_on_another_day(named_tenant, bookable_listing):
    start = local_at(1, 0, 30)  # just after midnight: reminder goes out the previous evening
    make_booking(named_tenant, bookable_listing, start)
    assert services.send_due_reminders(start - timedelta(minutes=60)) == 1
    assert "openstreetmap" not in LocmemSmsBackend.outbox[0][1]


def test_command_runs(named_tenant, bookable_listing, capsys):
    make_booking(named_tenant, bookable_listing, timezone.now() + timedelta(minutes=60))
    call_command("send_viewing_reminders")
    assert "Sent 1 viewing reminder" in capsys.readouterr().out
