"""Tenant bill-pay API (US1, contracts/api.md "Bill pay"): own data only, tenant status view, saved accounts."""
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from bills import services
from bills.models import BillPayment, BillPurchase, SavedAccount
from bills.provider import LocmemBillPayBackend
from tests.conftest import DAWASA_ACCOUNT, LUKU_METER, bill_payment, buy_bill, settle_bill

pytestmark = pytest.mark.django_db

PURCHASES = "/api/v1/me/bills/purchases/"
ACCOUNTS = "/api/v1/me/bills/accounts/"


@pytest.fixture
def stranger(db):
    return get_user_model().objects.create_user("+255713999888")


def _purchase_for(user, **extra):
    return BillPurchase.objects.create(
        user=user, kind="luku", number=LUKU_METER, amount_tsh=5_000, fee_tsh=500, total_tsh=5_500, **extra
    )


@pytest.mark.parametrize("method,url", [
    ("get", "/api/v1/me/bills/settings/"),
    ("get", PURCHASES),
    ("get", f"{PURCHASES}1/"),
    ("post", f"{PURCHASES}1/pay/"),
    ("get", ACCOUNTS),
    ("post", ACCOUNTS),
    ("patch", f"{ACCOUNTS}1/"),
])
def test_login_required(api_client, method, url):
    assert getattr(api_client, method)(url, {}, format="json").status_code == 401


def test_settings_shape(tenant_client):
    assert tenant_client.get("/api/v1/me/bills/settings/").json() == {
        "fee_tsh": 500, "luku_min_tsh": 1_000, "luku_max_tsh": 500_000, "dawasa_min_tsh": 1_000,
    }


def test_only_own_purchases(named_client, stranger):
    theirs = _purchase_for(stranger)
    mine = buy_bill(named_client).json()
    listed = named_client.get(PURCHASES).json()
    assert [p["id"] for p in listed["results"]] == [mine["id"]]
    assert named_client.get(f"{PURCHASES}{theirs.pk}/").status_code == 404
    res = named_client.post(f"{PURCHASES}{theirs.pk}/pay/", {"provider": "mpesa", "payer_phone": "0754000111"},
                            format="json")
    assert res.status_code == 404


@pytest.mark.parametrize("status,shown", [
    ("awaiting_payment", "awaiting_payment"),
    ("payment_failed", "payment_failed"),
    ("paid", "processing"),
    ("delivery_failed", "processing"),
    ("refund_pending", "refund_in_progress"),
    ("refund_failed", "refund_in_progress"),
    ("refunded", "refunded"),
])
def test_tenant_status_mapping(tenant_client, tenant, status, shown):
    purchase = _purchase_for(tenant, status=status, token="12345678901234567890")
    body = tenant_client.get(f"{PURCHASES}{purchase.pk}/").json()
    assert body["status"] == shown
    assert body["token"] == ""  # never before delivery


def test_token_shown_once_delivered(named_client, bill_purchase, run_commits):
    res = named_client.get(f"{PURCHASES}{bill_purchase.pk}/").json()
    assert res["token"] == res["units"] == ""
    settle_bill(bill_payment(bill_purchase))
    res = named_client.get(f"{PURCHASES}{bill_purchase.pk}/").json()
    assert res["status"] == "delivered" and len(res["token"]) == 20 and res["units"]
    assert "delivery_error" not in res and "refund_due_at" not in res and "user" not in res


def test_purchases_are_paginated(tenant_client, tenant):
    for _ in range(21):
        _purchase_for(tenant)
    page = tenant_client.get(PURCHASES).json()
    assert page["count"] == 21 and len(page["results"]) == 20 and page["next"]
    assert len(tenant_client.get(page["next"]).json()["results"]) == 1


# --- Saved accounts -----------------------------------------------------------------------------


def _save(client, number=LUKU_METER, kind="luku", nickname="Nyumbani"):
    return client.post(ACCOUNTS, {"kind": kind, "number": number, "nickname": nickname}, format="json")


def test_save_and_list_account(tenant_client):
    res = _save(tenant_client, number="0123 4567 890")
    assert res.status_code == 201
    assert res.json() == {
        "id": res.json()["id"], "kind": "luku", "number": LUKU_METER, "nickname": "Nyumbani",
        "customer_name": "TEST CUSTOMER",
    }
    assert [a["nickname"] for a in tenant_client.get(ACCOUNTS).json()] == ["Nyumbani"]


def test_duplicate_account_refused(tenant_client):
    _save(tenant_client)
    res = _save(tenant_client, nickname="Again")
    assert res.status_code == 400 and res.json()["code"] == "duplicate"


def test_unknown_account_not_saved(tenant_client):
    LocmemBillPayBackend.not_found = {LUKU_METER}
    res = _save(tenant_client)
    assert res.status_code == 404 and res.json()["code"] == "account_not_found"
    assert not SavedAccount.objects.exists()


def test_limit_of_ten_accounts(tenant_client, tenant):
    for i in range(SavedAccount.MAX_PER_USER):
        SavedAccount.objects.create(user=tenant, kind="dawasa", number=f"55{i:05d}", nickname=f"A{i}")
    res = _save(tenant_client)
    assert res.status_code == 400 and res.json()["code"] == "limit_reached"


def test_patch_changes_only_nickname(tenant_client):
    account = _save(tenant_client).json()
    res = tenant_client.patch(f"{ACCOUNTS}{account['id']}/",
                              {"nickname": "Ofisini", "number": DAWASA_ACCOUNT, "kind": "dawasa"}, format="json")
    assert res.status_code == 200
    assert res.json()["nickname"] == "Ofisini"
    assert res.json()["number"] == LUKU_METER and res.json()["kind"] == "luku"


def test_delete_account(tenant_client):
    account = _save(tenant_client).json()
    assert tenant_client.delete(f"{ACCOUNTS}{account['id']}/").status_code == 204
    assert tenant_client.get(ACCOUNTS).json() == []


def test_other_users_accounts_are_hidden(tenant_client, stranger):
    theirs = SavedAccount.objects.create(user=stranger, kind="luku", number=LUKU_METER, nickname="Theirs")
    assert tenant_client.get(ACCOUNTS).json() == []
    assert tenant_client.patch(f"{ACCOUNTS}{theirs.pk}/", {"nickname": "Mine"}, format="json").status_code == 404
    assert tenant_client.delete(f"{ACCOUNTS}{theirs.pk}/").status_code == 404
    theirs.refresh_from_db()
    assert theirs.nickname == "Theirs"


def test_retry_pay_after_failed_payment(named_client, bill_purchase, run_commits):
    settle_bill(bill_payment(bill_purchase), ok=False)
    res = named_client.post(f"{PURCHASES}{bill_purchase.pk}/pay/",
                            {"provider": "airtel", "payer_phone": "0684000111"}, format="json")
    assert res.status_code == 200, res.json()
    assert res.json()["status"] == "awaiting_payment" and res.json()["provider"] == "airtel"


def test_cannot_pay_a_delivered_purchase(named_client, paid_purchase):
    res = named_client.post(f"{PURCHASES}{paid_purchase.pk}/pay/",
                            {"provider": "mpesa", "payer_phone": "0754000111"}, format="json")
    assert res.status_code == 409 and res.json()["code"] == "not_payable"


def test_pending_wallet_payment_blocks_a_second_one(named_client, bill_purchase):
    res = named_client.post(f"{PURCHASES}{bill_purchase.pk}/pay/",
                            {"provider": "mpesa", "payer_phone": "0754000111"}, format="json")
    assert res.status_code == 409 and res.json()["code"] == "payment_pending"
    # After the replace window the pending collect can be replaced.
    BillPayment.objects.filter(purchase=bill_purchase).update(
        created_at=timezone.now() - services.REPLACEABLE_AFTER - timedelta(minutes=1)
    )
    res = named_client.post(f"{PURCHASES}{bill_purchase.pk}/pay/",
                            {"provider": "mpesa", "payer_phone": "0754000111"}, format="json")
    assert res.status_code == 200, res.json()
    assert BillPayment.objects.filter(purchase=bill_purchase, status="closed").count() == 1
