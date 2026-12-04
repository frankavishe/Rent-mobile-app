"""US2: alerts to the caretaker or landlord, tenant confirmation, failure logging (R3, R4, R7)."""
import pytest

from accounts.sms import LocmemSmsBackend
from tests.conftest import book_viewing, collect_attempt, local_at, settle
from viewings import services
from viewings.messaging import LocmemWhatsAppBackend
from viewings.models import NotificationLog

pytestmark = pytest.mark.django_db

TENANT_PHONE = "+255712345678"


def book(named_client, listing, start=None):
    start = start or local_at(1, 10)
    res = book_viewing(named_client, listing, start)
    assert res.status_code == 201, res.content
    settle(collect_attempt(res.json()["id"]))
    return res.json()


def sms_to(phone):
    return [m for p, m in LocmemSmsBackend.outbox if p == phone]


def test_landlord_gets_sms_alert_in_swahili(named_client, bookable_listing, landlord, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        book(named_client, bookable_listing)
    alerts = sms_to(landlord.phone)
    assert len(alerts) == 1
    text = alerts[0]
    assert "Asha Mwinyi" in text
    assert "atakuja kuangalia" in text
    assert "10:00" in text
    assert "Master room near Shekilango" in text
    assert TENANT_PHONE not in text and TENANT_PHONE[4:] not in text
    log = NotificationLog.objects.get(kind="alert")
    assert log.ok and log.recipient_role == "landlord" and log.channel == "sms"


def test_caretaker_on_whatsapp_in_english(named_client, bookable_listing, landlord, django_capture_on_commit_callbacks):
    landlord.caretaker_name = "Baraka"
    landlord.caretaker_phone = "0765 333 444"
    landlord.caretaker_channel = "whatsapp"
    landlord.caretaker_language = "en"
    landlord.save()
    with django_capture_on_commit_callbacks(execute=True):
        book(named_client, bookable_listing)
    assert sms_to(landlord.phone) == []
    assert len(LocmemWhatsAppBackend.outbox) == 1
    phone, text = LocmemWhatsAppBackend.outbox[0]
    assert phone == "+255765333444"
    assert "Asha Mwinyi is coming to view" in text
    assert TENANT_PHONE not in text
    assert NotificationLog.objects.get(kind="alert").recipient_role == "caretaker"


def test_tenant_gets_confirmation_in_their_language(named_client, named_tenant, bookable_listing, django_capture_on_commit_callbacks):
    named_tenant.preferred_language = "en"
    named_tenant.save()
    with django_capture_on_commit_callbacks(execute=True):
        book(named_client, bookable_listing)
    confirmations = sms_to(TENANT_PHONE)
    assert len(confirmations) == 1
    assert "is booked for" in confirmations[0]
    assert "Sinza Mori" in confirmations[0]


def test_failed_send_keeps_booking_and_can_be_resent(named_client, bookable_listing, landlord, settings, django_capture_on_commit_callbacks):
    settings.SMS_BACKEND = "tests.test_viewings_notifications.FailingSms"
    with django_capture_on_commit_callbacks(execute=True):
        body = book(named_client, bookable_listing)
    assert named_client.get(f"/api/v1/me/viewings/{body['id']}/").json()["status"] == "confirmed"
    log = NotificationLog.objects.get(kind="alert")
    assert not log.ok and "gateway down" in log.error

    settings.SMS_BACKEND = "accounts.sms.LocmemSmsBackend"
    again = services.resend(log)
    assert again.ok and again.pk != log.pk
    assert len(sms_to(landlord.phone)) == 1


def test_invalid_landlord_phone_is_logged(named_client, bookable_listing, landlord, django_capture_on_commit_callbacks):
    landlord.phone = "12345"
    landlord.save()
    with django_capture_on_commit_callbacks(execute=True):
        book(named_client, bookable_listing)
    log = NotificationLog.objects.get(kind="alert")
    assert not log.ok and "phone" in log.error.lower()


class FailingSms:
    def send(self, phone, message):
        raise RuntimeError("gateway down")
