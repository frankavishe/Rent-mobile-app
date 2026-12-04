"""US2: every booking outcome settles the deposit by a fixed rule (research R6, R7)."""
from datetime import timedelta

import pytest
from django.utils import timezone

from accounts.models import User
from accounts.sms import LocmemSmsBackend
from deposits import services as deposits
from deposits.gateway import LocmemMobileMoneyBackend
from deposits.models import Deposit, PaymentAttempt, RentCredit
from tests.conftest import PAYER_PHONE, settle
from viewings import services
from viewings.messaging import LocmemWhatsAppBackend
from viewings.models import NotificationLog, ViewingBooking

pytestmark = pytest.mark.django_db

TENANT_PHONE = "+255712345678"


@pytest.fixture
def staff(db):
    return User.objects.create_superuser("+255700000001")


def after_start(booking):
    return booking.starts_at + timedelta(minutes=5)


def refunds():
    return [a for d, a in LocmemMobileMoneyBackend.outbox if d == "refund"]


def tenant_sms():
    return [m for p, m in LocmemSmsBackend.outbox if p == TENANT_PHONE]


def reload(booking):
    return Deposit.objects.get(booking=booking)


def test_tenant_cancel_refunds_in_full(named_client, paid_booking, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        res = named_client.post(f"/api/v1/me/viewings/{paid_booking.pk}/cancel/")
    assert res.status_code == 200
    assert res.json()["deposit"]["status"] == "refund_in_progress"
    [attempt] = refunds()
    assert attempt.amount_tsh == 5000 and attempt.phone == PAYER_PHONE and attempt.provider == "mpesa"
    assert reload(paid_booking).status == "refund_pending"

    with django_capture_on_commit_callbacks(execute=True):
        settle(PaymentAttempt.objects.get(direction="refund"))
    assert reload(paid_booking).status == "refunded"
    assert NotificationLog.objects.filter(kind="refunded", recipient_role="tenant").count() == 1
    assert any("TSh 5,000" in m and "M-Pesa" in m for m in tenant_sms())


def test_staff_cancel_refunds(paid_booking, staff, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        services.cancel_by_staff(paid_booking, staff, "Landlord unavailable")
    deposit = reload(paid_booking)
    assert deposit.status == "refund_pending" and deposit.settled_by == staff
    assert len(refunds()) == 1


def test_attended_refunds(paid_booking, staff, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        services.mark_attended(paid_booking, staff, now=after_start(paid_booking))
    assert reload(paid_booking).status == "refund_pending"
    assert len(refunds()) == 1
    assert not RentCredit.objects.exists()


def test_attended_taking_the_room_credits(named_client, paid_booking, staff, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        services.mark_attended(paid_booking, staff, now=after_start(paid_booking), taking_room=True)
    deposit = reload(paid_booking)
    assert deposit.status == "credited" and deposit.settled_by == staff and deposit.settled_at
    credit = RentCredit.objects.get()
    assert credit.amount_tsh == 5000 and credit.tenant == paid_booking.tenant
    assert credit.listing == paid_booking.listing
    assert refunds() == []
    assert NotificationLog.objects.filter(kind="credited").count() == 1
    assert any("count toward your rent" in m or "kodi" in m for m in tenant_sms())
    assert deposits.credit_total(paid_booking.tenant) == 5000


def test_no_show_forfeits(paid_booking, staff, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        services.mark_no_show(paid_booking, staff, now=after_start(paid_booking))
    deposit = reload(paid_booking)
    assert deposit.status == "forfeited" and deposit.settled_at
    assert refunds() == []
    assert NotificationLog.objects.filter(kind="forfeited").count() == 1


def test_failed_refund_shows_in_progress_to_tenant(named_client, paid_booking, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        named_client.post(f"/api/v1/me/viewings/{paid_booking.pk}/cancel/")
        settle(PaymentAttempt.objects.get(direction="refund"), ok=False)
    assert reload(paid_booking).status == "refund_failed"
    detail = named_client.get(f"/api/v1/me/viewings/{paid_booking.pk}/").json()
    assert detail["deposit"]["status"] == "refund_in_progress"


def test_provider_down_on_refund_marks_it_failed(named_client, paid_booking, django_capture_on_commit_callbacks):
    LocmemMobileMoneyBackend.fail_next = True
    with django_capture_on_commit_callbacks(execute=True):
        named_client.post(f"/api/v1/me/viewings/{paid_booking.pk}/cancel/")
    assert reload(paid_booking).status == "refund_failed"
    assert PaymentAttempt.objects.get(direction="refund").status == "failed"


def test_outcomes_are_final(paid_booking, staff):
    services.mark_no_show(paid_booking, staff, now=after_start(paid_booking))
    deposit = reload(paid_booking)
    for action in (deposits.refund, deposits.forfeit, deposits.credit):
        with pytest.raises(deposits.DepositActionRefused):
            action(deposit)
    assert reload(paid_booking).status == "forfeited"


def test_booking_without_deposit_keeps_phase3_rules(named_tenant, bookable_listing, staff):
    start = timezone.now() - timedelta(hours=1)
    booking = ViewingBooking.objects.create(
        tenant=named_tenant, listing=bookable_listing, starts_at=start, ends_at=start + timedelta(minutes=30)
    )
    services.mark_no_show(booking, staff)
    booking.refresh_from_db()
    assert booking.status == "no_show"
    assert not Deposit.objects.exists()


def test_landlord_messages_never_mention_the_deposit(named_client, paid_booking, landlord, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        named_client.post(f"/api/v1/me/viewings/{paid_booking.pk}/cancel/")
    landlord_texts = [m for p, m in LocmemSmsBackend.outbox + LocmemWhatsAppBackend.outbox if p != TENANT_PHONE]
    assert landlord_texts
    for text in landlord_texts:
        assert "TSh" not in text and "amana" not in text.lower() and "deposit" not in text.lower()
