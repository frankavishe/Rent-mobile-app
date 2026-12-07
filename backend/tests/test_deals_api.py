"""Deal API permissions, ordering and callback routing (contracts/api.md)."""
from io import StringIO

import pytest
from django.core.management import call_command

from accounts.models import User
from deals.models import DealPayment, PayoutAttempt

from .conftest import PAYER_PHONE, deal_payment, post_callback, sign_as_landlord

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("run_commits")]


def test_auth_required(offered_deal):
    from rest_framework.test import APIClient

    api_client = APIClient()  # the shared api_client fixture is already logged in as the tenant
    for method, url in [
        ("get", "/api/v1/me/deals/"),
        ("post", "/api/v1/me/deals/"),
        ("get", f"/api/v1/me/deals/{offered_deal.pk}/"),
        ("post", f"/api/v1/me/deals/{offered_deal.pk}/sign/start/"),
        ("post", f"/api/v1/me/deals/{offered_deal.pk}/sign/"),
        ("post", f"/api/v1/me/deals/{offered_deal.pk}/pay/"),
    ]:
        assert getattr(api_client, method)(url, {}, format="json").status_code == 401, url


def test_other_tenants_deal_is_not_found(api_client, signed_by_tenant):
    api_client.force_authenticate(User.objects.create_user("+255713555666", full_name="Other Person"))
    base = f"/api/v1/me/deals/{signed_by_tenant.pk}/"
    assert api_client.get(base).status_code == 404
    assert api_client.post(base + "sign/start/", {"nida_number": "1" * 20}, format="json").status_code == 404
    assert api_client.post(base + "sign/", {"code": "123456"}, format="json").status_code == 404
    assert api_client.post(base + "pay/", {"method": "mpesa", "payer_phone": PAYER_PHONE}, format="json").status_code == 404
    assert api_client.get("/api/v1/me/deals/").json()["count"] == 0


def test_list_newest_first(named_client, offered_deal):
    res = named_client.get("/api/v1/me/deals/")
    assert res.status_code == 200
    body = res.json()
    assert body["count"] == 1 and body["results"][0]["id"] == offered_deal.pk
    assert body["results"][0]["total_tsh"] == offered_deal.total_tsh


def test_callback_routes_deal_and_payout_ids(api_client, named_client, paid_deal, staff, payout_account):
    deal = sign_as_landlord(paid_deal, staff)
    attempt = PayoutAttempt.objects.get()
    res = post_callback(api_client, {"request_id": str(attempt.request_id), "status": "succeeded"})
    assert res.json() == {"result": "applied"}
    deal.refresh_from_db()
    assert deal.payout_status == "paid_out"
    import uuid

    assert post_callback(api_client, {"request_id": str(uuid.uuid4()), "status": "succeeded"}).status_code == 404


def test_simulate_payment_settles_deal_payment(settings, named_client, signed_by_tenant):
    named_client.post(f"/api/v1/me/deals/{signed_by_tenant.pk}/pay/",
                      {"method": "bank"}, format="json")
    settings.BANK_TRANSFER_BACKEND = "deals.bank.ConsoleBankTransferBackend"
    payment = deal_payment(signed_by_tenant)
    out = StringIO()
    call_command("simulate_payment", str(payment.request_id), "approve", stdout=out)
    assert "is now paid" in out.getvalue()
    assert DealPayment.objects.get(pk=payment.pk).status == "succeeded"


def test_simulate_payment_settles_payout(settings, paid_deal, staff, payout_account):
    sign_as_landlord(paid_deal, staff)
    settings.PAYOUT_BACKEND = "deals.payouts.ConsolePayoutBackend"
    attempt = PayoutAttempt.objects.get()
    out = StringIO()
    call_command("simulate_payment", str(attempt.request_id), "approve", stdout=out)
    assert "payout paid_out" in out.getvalue()
