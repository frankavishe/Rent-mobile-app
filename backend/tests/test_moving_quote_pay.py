"""Quoting and paying for a move (US3 scenarios 3–4; US4 scenario 1; research R4/R6)."""
from datetime import timedelta

import pytest
from django.utils import timezone

from accounts.sms import LocmemSmsBackend
from deposits.gateway import LocmemMobileMoneyBackend
from moving import services
from moving.models import MovePayment, MoverPartner, MovingSettings
from tests.conftest import (
    MOVER_PHONE,
    PAYER_PHONE,
    move_payment,
    pay_move,
    post_callback,
    settle_move,
)
from viewings.models import NotificationLog

pytestmark = pytest.mark.django_db


def test_quote_snapshots_price_commission_and_share(move_request, mover, staff):
    move = services.send_quote(move_request, staff, mover, 85_005)
    assert move.status == "quoted" and move.price_tsh == 85_005
    assert move.commission_percent == 10
    assert move.commission_tsh == 8_501 and move.mover_share_tsh == 76_504  # half-up
    assert move.commission_tsh + move.mover_share_tsh == move.price_tsh
    assert move.quoted_by == staff and move.mover == mover


def test_later_setting_change_keeps_the_quote(quoted_move):
    cfg = MovingSettings.current()
    cfg.commission_percent = 20
    cfg.save()
    quoted_move.refresh_from_db()
    assert quoted_move.commission_percent == 10 and quoted_move.commission_tsh == 8_000


def test_expiry_is_offer_window_but_never_past_window_start(move_request, mover, staff):
    now = timezone.now()
    move = services.send_quote(move_request, staff, mover, 50_000, now=now)
    assert move.quote_expires_at == now + timedelta(hours=24)
    late = move_request.window_start - timedelta(hours=3)
    move = services.send_quote(move_request, staff, mover, 50_000, now=late)
    assert move.quote_expires_at == move_request.window_start


def test_quote_needs_active_mover_with_the_size(move_request, staff):
    canter_only = MoverPartner.objects.create(
        name="Big Trucks", phone="+255765000200", sizes=["canter"], wallet_provider="airtel",
        wallet_phone="+255785000200",
    )
    with pytest.raises(services.ActionRefused):
        services.send_quote(move_request, staff, canter_only, 50_000)
    idle = MoverPartner.objects.create(
        name="Idle", phone="+255765000201", sizes=["kirikuu"], wallet_provider="mpesa",
        wallet_phone="+255765000202", active=False,
    )
    with pytest.raises(services.ActionRefused):
        services.send_quote(move_request, staff, idle, 50_000)
    with pytest.raises(services.ActionRefused):
        services.send_quote(move_request, staff, MoverPartner(sizes=["kirikuu"], active=True), 0)


def test_quote_tells_tenant(move_request, mover, staff, run_commits, named_tenant):
    services.send_quote(move_request, staff, mover, 80_000)
    to, body = LocmemSmsBackend.outbox[-1]
    assert to == named_tenant.phone and "80,000" in body
    log = NotificationLog.objects.get(kind="move_quoted")
    assert log.booking is None and log.subject == f"move:{move_request.pk}"


def test_tenant_sees_quote(named_client, quoted_move):
    body = named_client.get(f"/api/v1/me/moves/{quoted_move.pk}/").json()
    assert body["status"] == "quoted" and body["price_tsh"] == 80_000
    assert body["quote_expires_at"] and body["can_pay"] is True
    assert body["mover"] is None


def test_pay_collects_the_price(named_client, quoted_move):
    res = pay_move(named_client, quoted_move)
    assert res.status_code == 200, res.json()
    direction, attempt = LocmemMobileMoneyBackend.outbox[-1]
    assert direction == "collect" and attempt.amount_tsh == 80_000
    payment = res.json()["payment"]
    assert payment["status"] == "pending" and payment["provider"] == "mpesa"
    assert payment["payer_phone_masked"].endswith(PAYER_PHONE[-3:])


def test_pay_errors(named_client, quoted_move, move_request):
    assert pay_move(named_client, quoted_move, provider="paypal").json()["code"] == "invalid_provider"
    assert pay_move(named_client, quoted_move, payer_phone="12").json()["code"] == "invalid_phone"
    assert pay_move(named_client, quoted_move).status_code == 200
    res = pay_move(named_client, quoted_move)
    assert res.status_code == 409 and res.json()["code"] == "payment_pending"


def test_pay_unquoted_is_refused(named_client, move_request):
    res = pay_move(named_client, move_request)
    assert res.status_code == 409 and res.json()["code"] == "not_payable"


def test_pay_after_expiry_is_refused(named_client, quoted_move):
    quoted_move.quote_expires_at = timezone.now() - timedelta(minutes=1)
    quoted_move.save()
    res = pay_move(named_client, quoted_move)
    assert res.status_code == 409 and res.json()["code"] == "quote_expired"


def test_gateway_down_saves_nothing(named_client, quoted_move):
    LocmemMobileMoneyBackend.fail_next = True
    res = pay_move(named_client, quoted_move)
    assert res.status_code == 503 and res.json()["code"] == "payment_unavailable"
    assert not MovePayment.objects.exists()


def test_approved_payment_books_and_sends_job_sheet(booked_move, named_tenant, mover, named_client):
    assert booked_move.booked_at is not None
    sent = {to: body for to, body in LocmemSmsBackend.outbox}
    tenant_sms = sent[named_tenant.phone]
    assert mover.name in tenant_sms and MOVER_PHONE in tenant_sms
    job = sent[MOVER_PHONE]
    assert "maps.google.com/?q=-6.790000,39.210000" in job
    assert "maps.google.com/?q=-6.770000,39.220000" in job
    assert "08:00–11:00" in job and "wasaidizi 2" in job and "Blue gate" in job
    assert "Asha" in job and named_tenant.phone in job and "Mwinyi" not in job
    assert NotificationLog.objects.get(kind="move_job").recipient_role == "mover"
    body = named_client.get(f"/api/v1/me/moves/{booked_move.pk}/").json()
    assert body["status"] == "booked" and body["mover"] == {"name": mover.name, "phone": MOVER_PHONE}
    assert body["payment"]["status"] == "succeeded" and body["can_pay"] is False


def test_job_sheet_has_no_landlord_data(closed_deal, named_client, mover, staff, run_commits):
    landlord = closed_deal.listing.landlord
    res = named_client.get("/api/v1/me/moves/defaults/").json()
    move_id = named_client.post("/api/v1/me/moves/", {
        "size": "kirikuu", "move_date": (timezone.localdate() + timedelta(days=2)).isoformat(),
        "window": "midday", "pickup": {"lat": -6.8, "lng": 39.2}, "destination": res["destination"],
        "helpers": 0,
    }, format="json").json()["id"]
    move = services.MoveRequest.objects.get(pk=move_id)
    services.send_quote(move, staff, mover, 60_000)
    pay_move(named_client, move)
    settle_move(move_payment(move))
    job = next(body for to, body in LocmemSmsBackend.outbox if to == MOVER_PHONE)
    for leaked in (landlord.full_name, landlord.phone, closed_deal.listing.title):
        assert leaked not in job


def test_duplicate_callback_books_once(api_client, named_client, quoted_move, run_commits):
    pay_move(named_client, quoted_move)
    payment = move_payment(quoted_move)
    body = {"request_id": str(payment.request_id), "status": "succeeded", "amount_tsh": 80_000}
    assert post_callback(api_client, body).json() == {"result": "applied"}
    assert post_callback(api_client, body).json() == {"result": "duplicate"}
    assert NotificationLog.objects.filter(kind="move_job").count() == 1


def test_declined_payment_keeps_quote_payable(named_client, quoted_move):
    pay_move(named_client, quoted_move)
    assert settle_move(move_payment(quoted_move), ok=False) == "applied"
    quoted_move.refresh_from_db()
    assert quoted_move.status == "quoted"
    body = named_client.get(f"/api/v1/me/moves/{quoted_move.pk}/").json()
    assert body["payment"]["status"] == "failed" and body["can_pay"] is True
    assert pay_move(named_client, quoted_move).status_code == 200


def test_wrong_amount_is_refunded(named_client, quoted_move, run_commits):
    pay_move(named_client, quoted_move)
    assert settle_move(move_payment(quoted_move), amount=50_000) == "refunded"
    quoted_move.refresh_from_db()
    assert quoted_move.status == "quoted"
    refund = move_payment(quoted_move, "refund")
    assert refund.amount_tsh == 50_000
    assert LocmemMobileMoneyBackend.outbox[-1][0] == "refund"


def test_requote_closes_pending_collect_and_late_success_is_refunded(
    named_client, quoted_move, mover, staff, run_commits
):
    pay_move(named_client, quoted_move)
    first = move_payment(quoted_move)
    services.send_quote(quoted_move, staff, mover, 90_000)
    first.refresh_from_db()
    assert first.status == "closed"
    assert settle_move(first) == "refunded"
    quoted_move.refresh_from_db()
    assert quoted_move.status == "quoted" and quoted_move.price_tsh == 90_000
    assert move_payment(quoted_move, "refund").amount_tsh == 80_000


def test_cannot_quote_booked_move(booked_move, mover, staff):
    with pytest.raises(services.ActionRefused):
        services.send_quote(booked_move, staff, mover, 10_000)


def test_unknown_request_id_falls_through(api_client):
    import uuid

    res = post_callback(api_client, {"request_id": str(uuid.uuid4()), "status": "succeeded"})
    assert res.status_code == 404


def test_admin_quote_view_offers_only_matching_movers_and_sends(client, staff, move_request, mover):
    MoverPartner.objects.create(
        name="Canter Only", phone="+255765000300", sizes=["canter"], wallet_provider="mpesa",
        wallet_phone="+255765000301",
    )
    client.force_login(staff)
    url = f"/admin/moving/moverequest/{move_request.pk}/quote/"
    page = client.get(url)
    assert page.status_code == 200
    assert "Juma Movers" in page.content.decode() and "Canter Only" not in page.content.decode()
    res = client.post(url, {"mover": mover.pk, "price_tsh": 70_000})
    assert res.status_code == 302
    move_request.refresh_from_db()
    assert move_request.status == "quoted" and move_request.price_tsh == 70_000


def test_admin_cancel_action_needs_reason(client, staff, quoted_move):
    client.force_login(staff)
    url = "/admin/moving/moverequest/"
    data = {"action": "action_cancel", "_selected_action": [quoted_move.pk], "apply": "1", "reason": ""}
    client.post(url, data)
    quoted_move.refresh_from_db()
    assert quoted_move.status == "quoted"
    data["reason"] = "Mover unavailable"
    client.post(url, data)
    quoted_move.refresh_from_db()
    assert quoted_move.status == "cancelled_staff" and quoted_move.cancel_reason == "Mover unavailable"
