"""Messages that are not about a viewing (Phase 7 add-ons) are logged without a booking (R10)."""
import pytest

from accounts.sms import LocmemSmsBackend
from viewings import messaging
from viewings import services as viewing_services
from viewings.models import NotificationLog

pytestmark = pytest.mark.django_db


def test_deliver_without_booking_logs_subject():
    log = viewing_services._deliver(
        None, NotificationLog.Kind.BILL_DELIVERED, NotificationLog.Role.TENANT, "+255712345678",
        messaging.SMS, "sw", "Token: 1234", subject="bill:7",
    )
    assert log.ok and log.booking is None and log.subject == "bill:7"
    assert LocmemSmsBackend.outbox[-1] == ("+255712345678", "Token: 1234")


def test_resend_keeps_subject():
    log = viewing_services._deliver(
        None, NotificationLog.Kind.MOVE_JOB, NotificationLog.Role.MOVER,
        "+255712345678", messaging.SMS, "sw", "Kazi", subject="move:3",
    )
    again = viewing_services.resend(log)
    assert again.pk != log.pk and again.subject == "move:3" and again.booking is None and again.ok
