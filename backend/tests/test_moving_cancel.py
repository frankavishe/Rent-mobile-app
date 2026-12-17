"""Quote expiry and cancellations (US3 scenarios 5–7; research R6)."""
from datetime import timedelta

import pytest

from accounts.sms import LocmemSmsBackend
from deposits.gateway import LocmemMobileMoneyBackend
from moving import services
from moving.models import MovingSettings
from tests.conftest import MOVER_PHONE, move_payment, pay_move, settle_move
from viewings.models import NotificationLog

pytestmark = pytest.mark.django_db


def test_process_expires_unpaid_quotes_and_tells_tenant(quoted_move, named_tenant, run_commits):
    assert services.process(now=quoted_move.quote_expires_at - timedelta(seconds=1)) == 0
    assert services.process(now=quoted_move.quote_expires_at) == 1
    quoted_move.refresh_from_db()
    assert quoted_move.status == "quote_expired"
    assert LocmemSmsBackend.outbox[-1][0] == named_tenant.phone
    assert NotificationLog.objects.filter(kind="move_expired").count() == 1
    assert services.process(now=quoted_move.quote_expires_at) == 0  # idempotent


def test_expired_quote_api_state(named_client, quoted_move):
    services.process(now=quoted_move.quote_expires_at)
    body = named_client.get(f"/api/v1/me/moves/{quoted_move.pk}/").json()
    assert body["status"] == "quote_expired" and body["can_pay"] is False
    res = pay_move(named_client, quoted_move)
    assert res.status_code == 409 and res.json()["code"] == "quote_expired"


def test_payment_confirmed_after_expiry_is_refunded(named_client, quoted_move, run_commits):
    pay_move(named_client, quoted_move)
    payment = move_payment(quoted_move)
    services.process(now=quoted_move.quote_expires_at)
    payment.refresh_from_db()
    assert payment.status == "closed"
    assert settle_move(payment) == "refunded"
    quoted_move.refresh_from_db()
    assert quoted_move.status == "quote_expired"
    assert move_payment(quoted_move, "refund").amount_tsh == 80_000


def test_tenant_withdraws_unpaid_request(named_client, move_request):
    res = named_client.post(f"/api/v1/me/moves/{move_request.pk}/cancel/")
    assert res.status_code == 200 and res.json()["status"] == "cancelled_tenant"
    assert not LocmemMobileMoneyBackend.outbox


def test_tenant_withdraws_quoted_move_with_pending_payment(named_client, quoted_move, run_commits):
    pay_move(named_client, quoted_move)
    payment = move_payment(quoted_move)
    assert named_client.post(f"/api/v1/me/moves/{quoted_move.pk}/cancel/").status_code == 200
    payment.refresh_from_db()
    assert payment.status == "closed"
    assert settle_move(payment) == "refunded"  # the money that still arrives goes back


def test_tenant_cancels_booked_move_before_cutoff(named_client, booked_move, named_tenant):
    res = named_client.post(f"/api/v1/me/moves/{booked_move.pk}/cancel/")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "cancelled_tenant" and body["payment"]["status"] == "refund_in_progress"
    refund = move_payment(booked_move, "refund")
    assert refund.amount_tsh == 80_000 and LocmemMobileMoneyBackend.outbox[-1][0] == "refund"
    settle_move(refund)
    body = named_client.get(f"/api/v1/me/moves/{booked_move.pk}/").json()
    assert body["payment"]["status"] == "refunded"
    recipients = [to for to, _ in LocmemSmsBackend.outbox[-2:]]
    assert named_tenant.phone in recipients and MOVER_PHONE in recipients


def test_tenant_cannot_cancel_within_cutoff(named_client, booked_move):
    cutoff = booked_move.window_start - timedelta(hours=24)
    assert services.can_tenant_cancel(booked_move, now=cutoff)
    assert not services.can_tenant_cancel(booked_move, now=cutoff + timedelta(minutes=1))
    with pytest.raises(services.TooLate):
        services.cancel_by_tenant(booked_move, booked_move.user, now=cutoff + timedelta(minutes=1))
    booked_move.refresh_from_db()
    assert booked_move.status == "booked"


def test_too_late_over_api(named_client, booked_move):
    # The move is 3 days ahead; a 100-hour cut-off puts it inside the cut-off whatever the time.
    cfg = MovingSettings.current()
    cfg.cancel_cutoff_hours = 100
    cfg.save()
    quoted_move = booked_move
    body = named_client.get(f"/api/v1/me/moves/{quoted_move.pk}/").json()
    assert body["status"] == "booked" and body["can_cancel"] is False
    res = named_client.post(f"/api/v1/me/moves/{quoted_move.pk}/cancel/")
    assert res.status_code == 409 and res.json()["code"] == "too_late"


def test_cannot_cancel_final_move(named_client, move_request, staff):
    services.cancel_by_staff(move_request, staff, "Duplicate request")
    res = named_client.post(f"/api/v1/me/moves/{move_request.pk}/cancel/")
    assert res.status_code == 409 and res.json()["code"] == "not_cancellable"


def test_staff_cancel_needs_reason(booked_move, staff):
    with pytest.raises(services.ActionRefused):
        services.cancel_by_staff(booked_move, staff, "  ")


def test_staff_cancel_booked_refunds_and_tells_both(booked_move, staff, named_tenant):
    LocmemSmsBackend.outbox.clear()
    move = services.cancel_by_staff(booked_move, staff, "Truck broke down")
    assert move.status == "cancelled_staff" and move.cancelled_by == staff
    assert move.cancel_reason == "Truck broke down"
    assert move_payment(booked_move, "refund").amount_tsh == 80_000
    sent = dict(LocmemSmsBackend.outbox)
    assert "Truck broke down" in sent[named_tenant.phone] and "80,000" in sent[named_tenant.phone]
    assert MOVER_PHONE in sent


def test_staff_cancel_unpaid_has_no_refund_and_mover_not_told(quoted_move, staff, run_commits):
    services.cancel_by_staff(quoted_move, staff, "Tenant called to cancel")
    assert move_payment(quoted_move, "refund") is None
    assert all(to != MOVER_PHONE for to, _ in LocmemSmsBackend.outbox)
