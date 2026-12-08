"""US5: the tenant rent API (contracts/api.md), the shared callback and simulate_payment."""
from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from rent.models import RentMonth, RentPayment

from .conftest import (
    PAYER_PHONE, open_month, pay_rent, post_callback, rent_payment, rent_payout_attempt, settle_rent,
)

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("run_commits")]

SECRET_KEYS = {
    "fee_percent", "fee_tsh", "landlord_tsh", "payout", "payout_account", "provider_ref",
    "wallet_phone", "destination_phone", "caretaker_phone", "landlord", "payer_phone",
}


def _keys(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from _keys(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _keys(v)


def as_user(user):
    client = APIClient()
    if user is not None:
        client.force_authenticate(user)
    return client


@pytest.fixture
def client_(managed_tenancy):
    return as_user(managed_tenancy.deal.tenant)


@pytest.fixture
def stranger(db):
    return as_user(User.objects.create_user("+255713999888"))


def test_auth_required(managed_tenancy):
    api_client = as_user(None)
    month = open_month(managed_tenancy)
    for method, url in [
        ("get", "/api/v1/me/rent/"),
        ("get", f"/api/v1/me/rent/{managed_tenancy.pk}/months/"),
        ("post", f"/api/v1/me/rent/months/{month.pk}/pay/"),
        ("get", "/api/v1/me/rent/payments/1/"),
    ]:
        assert getattr(api_client, method)(url).status_code == 401


def test_my_rent_list(client_, managed_tenancy, landlord):
    res = client_.get("/api/v1/me/rent/")
    body = res.json()
    assert set(body) == {"count", "next", "previous", "results"} and body["count"] == 1
    item = body["results"][0]
    assert item["id"] == managed_tenancy.pk and item["status"] == "active"
    assert item["deal_reference"] == managed_tenancy.deal.reference
    assert item["listing"]["title"] == managed_tenancy.deal.listing.title
    nxt = item["next_month"]
    assert nxt["id"] == open_month(managed_tenancy).pk
    assert nxt["display_status"] == "due" and nxt["days_left"] == 0 and nxt["days_late"] == 0
    assert nxt["payable"] is True
    assert not SECRET_KEYS & set(_keys(body))
    assert landlord.phone not in res.content.decode()


def test_overdue_next_month(client_, managed_tenancy):
    month = open_month(managed_tenancy)
    RentMonth.objects.filter(pk=month.pk).update(due_date=timezone.localdate() - timedelta(days=4))
    nxt = client_.get("/api/v1/me/rent/").json()["results"][0]["next_month"]
    assert nxt["display_status"] == "overdue" and nxt["days_late"] == 4 and nxt["payable"] is True


def test_paused_next_month_not_payable(client_, managed_tenancy, staff):
    from rent import services

    services.pause(managed_tenancy, staff, "Dispute")
    item = client_.get("/api/v1/me/rent/").json()["results"][0]
    assert item["status"] == "paused" and item["next_month"]["payable"] is False


def test_pending_tenancies_and_other_tenants_hidden(stranger, closed_deal, staff):
    from rent import services

    services.start_management(closed_deal, staff)
    assert stranger.get("/api/v1/me/rent/").json()["count"] == 0
    assert as_user(closed_deal.tenant).get("/api/v1/me/rent/").json()["count"] == 0


def test_months_list_newest_first(client_, managed_tenancy):
    body = client_.get(f"/api/v1/me/rent/{managed_tenancy.pk}/months/").json()
    assert set(body) == {"count", "next", "previous", "results"}
    dues = [m["due_date"] for m in body["results"]]
    assert dues == sorted(dues, reverse=True)
    payable = [m["payable"] for m in body["results"]]
    assert payable == [False] * (len(payable) - 1) + [True]  # only the oldest open month
    assert not SECRET_KEYS & set(_keys(body))


def test_months_paginated(client_, managed_tenancy):
    from datetime import date

    from rent import schedule

    for i in range(3, 25):
        RentMonth.objects.create(
            tenancy=managed_tenancy, period_index=i, amount_tsh=1,
            due_date=schedule.due_date(managed_tenancy.first_due_date, i),
        )
    body = client_.get(f"/api/v1/me/rent/{managed_tenancy.pk}/months/").json()
    assert body["count"] == 25 and len(body["results"]) == 20 and body["next"]


def test_other_tenants_ids_are_404(stranger, managed_tenancy, client_):
    month = open_month(managed_tenancy)
    assert stranger.get(f"/api/v1/me/rent/{managed_tenancy.pk}/months/").status_code == 404
    assert pay_rent(stranger, month).status_code == 404
    assert stranger.get(f"/api/v1/me/rent/payments/{month.pk}/").status_code == 404


def test_payment_status_masked_and_private(client_, managed_tenancy):
    month = open_month(managed_tenancy)
    pay_id = pay_rent(client_, month).json()["id"]
    body = client_.get(f"/api/v1/me/rent/payments/{pay_id}/").json()
    assert body["status"] == "pending" and body["month_status"] == "open"
    assert body["payer_phone_masked"] and PAYER_PHONE not in str(body)
    assert not SECRET_KEYS & set(_keys(body))
    settle_rent(rent_payment(month))
    body = client_.get(f"/api/v1/me/rent/payments/{pay_id}/").json()
    assert body["status"] == "succeeded" and body["month_status"] == "paid"
    other = as_user(User.objects.create_user("+255713999666"))
    assert other.get(f"/api/v1/me/rent/payments/{pay_id}/").status_code == 404


def _callback(client, request_id, status="succeeded", amount=None):
    return post_callback(client, {
        "request_id": str(request_id), "status": status, "provider_ref": "X1",
        "amount_tsh": amount, "error": "",
    })


def test_callback_routes_rent_payment_and_payout(client_, managed_tenancy, client):
    month = open_month(managed_tenancy)
    pay_rent(client_, month)
    payment = rent_payment(month)
    res = _callback(client, payment.request_id, amount=payment.amount_tsh)
    assert res.status_code == 200 and res.json() == {"result": "applied"}
    assert _callback(client, payment.request_id, amount=payment.amount_tsh).json() == {"result": "duplicate"}
    attempt = rent_payout_attempt(month)
    assert _callback(client, attempt.request_id).json() == {"result": "applied"}
    attempt.refresh_from_db()
    assert attempt.status == "succeeded"


def test_callback_unknown_everywhere_is_404(client, db):
    import uuid

    assert _callback(client, uuid.uuid4()).status_code == 404


def test_simulate_payment_settles_rent(settings, client_, managed_tenancy):
    month = open_month(managed_tenancy)
    pay_rent(client_, month)
    settings.MOBILE_MONEY_BACKEND = "deposits.gateway.ConsoleMobileMoneyBackend"
    settings.PAYOUT_BACKEND = "deals.payouts.ConsolePayoutBackend"
    out = StringIO()
    call_command("simulate_payment", str(rent_payment(month).request_id), "approve", stdout=out)
    month.refresh_from_db()
    assert month.status == "paid"
    attempt = rent_payout_attempt(month)
    call_command("simulate_payment", str(attempt.request_id), "approve", stdout=out)
    month.payout.refresh_from_db()
    assert month.payout.status == "paid_out"
    assert "rent month" in out.getvalue()
