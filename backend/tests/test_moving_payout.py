"""Completing moves and paying partner movers (US4; research R5)."""
import uuid

import pytest

from accounts.sms import LocmemSmsBackend
from deals.payouts import LocmemPayoutBackend
from moving import services
from moving.models import MovePayout, MovePayoutAttempt, MovingSettings
from tests.conftest import MOVER_PHONE, move_payout_attempt, post_callback
from viewings.models import NotificationLog

pytestmark = pytest.mark.django_db


def settle_payout(attempt, ok=True):
    return services.apply_result(
        attempt.request_id, ok, provider_ref=f"PAY-{attempt.pk}", error="" if ok else "Wallet closed",
    )


def test_complete_refused_unless_booked(move_request, quoted_move, staff):
    with pytest.raises(services.ActionRefused):
        services.complete(quoted_move, staff)
    services.cancel_by_staff(quoted_move, staff, "Mover sick")
    with pytest.raises(services.ActionRefused):
        services.complete(quoted_move, staff)
    assert not MovePayout.objects.exists()


def test_complete_refused_for_requested(move_request, staff):
    with pytest.raises(services.ActionRefused):
        services.complete(move_request, staff)


def test_complete_creates_payout_with_mover_wallet(completed_move, mover, staff):
    assert completed_move.status == "completed"
    assert completed_move.completed_by == staff and completed_move.completed_at is not None
    assert completed_move.payout_status == "pending"
    assert completed_move.payout.amount_tsh == 72_000  # 80,000 less 10%
    [attempt] = LocmemPayoutBackend.outbox
    assert attempt.amount_tsh == 72_000
    assert attempt.destination_kind == "wallet"
    assert attempt.destination_provider == "mpesa" and attempt.destination_phone == mover.wallet_phone
    assert MovePayoutAttempt.objects.get().provider_ref == f"LOC-PAY-{attempt.pk}"
    with pytest.raises(services.ActionRefused):
        services.complete(completed_move, staff)


def test_payout_success_pays_out_and_tells_mover(completed_move):
    attempt = move_payout_attempt(completed_move)
    assert settle_payout(attempt) == "applied"
    completed_move.refresh_from_db()
    assert completed_move.payout_status == "paid_out"
    sms = [body for to, body in LocmemSmsBackend.outbox if to == MOVER_PHONE and "Malipo" in body]
    assert len(sms) == 1 and "72,000" in sms[0] and "…112" in sms[0]
    assert NotificationLog.objects.filter(kind="mover_payout").count() == 1
    assert settle_payout(attempt) == "duplicate"
    attempt.refresh_from_db()
    assert attempt.duplicate_results == 1


def test_failed_payout_retry_and_no_second_success(completed_move, staff):
    first = move_payout_attempt(completed_move)
    assert settle_payout(first, ok=False) == "applied"
    completed_move.refresh_from_db()
    assert completed_move.payout_status == "failed"

    second = services.retry_payout(completed_move, staff)
    assert second.pk != first.pk and second.created_by == staff
    completed_move.refresh_from_db()
    assert completed_move.payout_status == "pending"
    with pytest.raises(services.ActionRefused):
        services.retry_payout(completed_move, staff)  # one pending at a time

    assert settle_payout(second) == "applied"
    completed_move.refresh_from_db()
    assert completed_move.payout_status == "paid_out"
    with pytest.raises(services.ActionRefused):
        services.retry_payout(completed_move, staff)
    with pytest.raises(services.ActionRefused):
        services.send_payout(completed_move, staff)
    assert MovePayoutAttempt.objects.filter(status="succeeded").count() == 1


def test_payout_outage_marks_failed(booked_move, staff):
    LocmemPayoutBackend.fail_next = True
    services.complete(booked_move, staff)
    booked_move.refresh_from_db()
    assert booked_move.payout_status == "failed"
    assert move_payout_attempt(booked_move).status == "failed"


def test_commission_change_does_not_touch_existing_quote(booked_move, staff):
    cfg = MovingSettings.current()
    cfg.commission_percent = 25
    cfg.save()
    services.complete(booked_move, staff)
    booked_move.refresh_from_db()
    assert booked_move.commission_percent == 10
    assert booked_move.payout.amount_tsh == 72_000


def test_callback_settles_mover_payout(api_client, completed_move):
    attempt = move_payout_attempt(completed_move)
    body = {"request_id": str(attempt.request_id), "status": "succeeded", "provider_ref": "MP-1"}
    assert post_callback(api_client, body).json() == {"result": "applied"}
    assert post_callback(api_client, body).json() == {"result": "duplicate"}
    completed_move.refresh_from_db()
    assert completed_move.payout_status == "paid_out"
    unknown = {"request_id": str(uuid.uuid4()), "status": "succeeded"}
    assert post_callback(api_client, unknown).status_code == 404
