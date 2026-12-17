"""Tenant financing endpoints (contracts/api.md "Rent-split financing")."""
import pytest
from rest_framework.test import APIClient

from accounts.models import User
from financing import services
from financing.lender import LocmemLenderBackend
from tests.conftest import sign_as_tenant_directly

pytestmark = pytest.mark.django_db

APPLICATION_KEYS = {
    "id", "status", "lender_name", "amount_tsh", "plan", "decision_reason", "created_at",
    "decided_at", "funded_at", "can_accept", "can_withdraw",
}


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def url(deal, suffix=""):
    return f"/api/v1/me/deals/{deal.pk}/financing/{suffix}"


def apply_body(client, deal, **overrides):
    info = client.get(url(deal)).json()
    data = {
        "income_band": "300k_700k", "income_source": "salaried", "employer": "Shule ya Msingi Mori",
        "consent": True, "consent_version": info["consent_version"], "language": "sw",
    }
    data.update(overrides)
    return client.post(url(deal, "apply/"), data, format="json")


def test_only_own_deals(financing_settings, offered_deal):
    other = client_for(User.objects.create_user("+255713000999"))
    assert other.get(url(offered_deal)).status_code == 404
    assert other.post(url(offered_deal, "apply/"), {}, format="json").status_code == 404
    assert APIClient().get(url(offered_deal)).status_code == 401


def test_unavailable_when_inactive(offered_deal):
    data = client_for(offered_deal.tenant).get(url(offered_deal)).json()
    assert data["available"] is False and data["application"] is None
    assert data["consent_text"] == "" and data["lender_name"] == ""


def test_available_shape(financing_settings, offered_deal):
    data = client_for(offered_deal.tenant).get(url(offered_deal)).json()
    assert data["available"] is True and data["lender_name"] == "Demo Lender"
    assert data["amount_tsh"] == offered_deal.total_tsh
    text, version = services.consent_for("sw")
    assert data["consent_text"] == text and data["consent_version"] == version
    en = client_for(offered_deal.tenant).get(url(offered_deal) + "?lang=en").json()
    assert en["consent_text"] == services.consent_for("en")[0]


def test_apply_creates_application(financing_settings, offered_deal):
    client = client_for(offered_deal.tenant)
    response = apply_body(client, offered_deal)
    assert response.status_code == 201
    body = response.json()
    assert set(body) == APPLICATION_KEYS
    assert body["status"] == "sent" and body["plan"] is None
    assert body["can_accept"] is False and body["can_withdraw"] is True
    text = str(body).lower()
    for forbidden in ("commission", "consent", "nida", "landlord", "lender_ref"):
        assert forbidden not in text
    data = client.get(url(offered_deal)).json()
    assert data["application"]["id"] == body["id"]
    assert apply_body(client, offered_deal).json()["code"] in ("application_open", "financing_unavailable")


def test_apply_errors(financing_settings, offered_deal):
    client = client_for(offered_deal.tenant)
    response = apply_body(client, offered_deal, consent=False)
    assert response.status_code == 400 and response.json()["code"] == "consent_required"
    response = apply_body(client, offered_deal, consent_version="stale")
    assert response.status_code == 400 and response.json()["code"] == "consent_required"
    assert apply_body(client, offered_deal, income_band="lots").status_code == 400
    LocmemLenderBackend.fail_next = True
    response = apply_body(client, offered_deal)
    assert response.status_code == 503 and response.json()["code"] == "lender_unavailable"
    assert apply_body(client, offered_deal).status_code == 201
    response = apply_body(client, offered_deal)
    assert response.status_code == 409 and response.json()["code"] == "application_open"


def test_apply_unavailable_is_409(financing_settings, requested_deal):
    response = client_for(requested_deal.tenant).post(
        url(requested_deal, "apply/"),
        {"income_band": "300k_700k", "income_source": "salaried", "consent": True,
         "consent_version": services.consent_for("sw")[1]},
        format="json",
    )
    assert response.status_code == 409 and response.json()["code"] == "financing_unavailable"


def test_approved_application_shape_and_accept(approved_application, run_commits):
    client = client_for(approved_application.user)
    deal = approved_application.deal
    data = client.get(url(deal)).json()["application"]
    assert data["status"] == "approved"
    assert data["plan"] == {"instalments": 6, "instalment_tsh": 152_000, "total_repayable_tsh": 912_000}
    assert data["can_accept"] is False  # not signed yet
    response = client.post(f"/api/v1/me/financing/{approved_application.pk}/accept/")
    assert response.status_code == 409 and response.json()["code"] == "not_signed"
    sign_as_tenant_directly(deal)
    assert client.get(url(deal)).json()["application"]["can_accept"] is True
    response = client.post(f"/api/v1/me/financing/{approved_application.pk}/accept/")
    assert response.status_code == 200 and response.json()["status"] == "accepted"
    response = client.post(f"/api/v1/me/financing/{approved_application.pk}/accept/")
    assert response.status_code == 409 and response.json()["code"] == "not_acceptable"


def test_withdraw(approved_application):
    client = client_for(approved_application.user)
    response = client.post(f"/api/v1/me/financing/{approved_application.pk}/withdraw/")
    assert response.status_code == 200 and response.json()["status"] == "withdrawn"
    assert response.json()["can_withdraw"] is False
    response = client.post(f"/api/v1/me/financing/{approved_application.pk}/withdraw/")
    assert response.status_code == 409 and response.json()["code"] == "not_withdrawable"


def test_other_users_cannot_act_on_an_application(approved_application):
    other = client_for(User.objects.create_user("+255713000999"))
    assert other.post(f"/api/v1/me/financing/{approved_application.pk}/accept/").status_code == 404
    assert other.post(f"/api/v1/me/financing/{approved_application.pk}/withdraw/").status_code == 404


def test_deal_endpoints_show_funding_source(signed_by_tenant):
    data = client_for(signed_by_tenant.tenant).get(f"/api/v1/me/deals/{signed_by_tenant.pk}/").json()
    assert data["funded_by"] is None and data["lender_name"] == ""
    items = client_for(signed_by_tenant.tenant).get("/api/v1/me/deals/").json()["results"]
    assert items[0]["funded_by"] is None
