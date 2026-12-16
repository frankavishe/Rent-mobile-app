"""Bill lookups (US1, FR-002): format checks, not found, provider down, DAWASA outstanding."""
import pytest

from bills.provider import LocmemBillPayBackend
from tests.conftest import DAWASA_ACCOUNT, LUKU_METER

pytestmark = pytest.mark.django_db
URL = "/api/v1/me/bills/lookup/"


def test_lookup_needs_login(api_client):
    assert api_client.post(URL, {"kind": "luku", "number": LUKU_METER}, format="json").status_code == 401


def test_luku_lookup_returns_customer(tenant_client):
    res = tenant_client.post(URL, {"kind": "luku", "number": "0123 4567 890"}, format="json")
    assert res.status_code == 200
    assert res.json() == {
        "kind": "luku", "number": LUKU_METER, "customer_name": "TEST CUSTOMER", "outstanding_tsh": None,
    }


def test_dawasa_lookup_returns_outstanding(tenant_client):
    LocmemBillPayBackend.outstanding = 41_000
    res = tenant_client.post(URL, {"kind": "dawasa", "number": DAWASA_ACCOUNT}, format="json")
    assert res.status_code == 200 and res.json()["outstanding_tsh"] == 41_000


@pytest.mark.parametrize("kind,number", [("luku", "12345"), ("luku", "1234567890123456"), ("luku", "12345abcde1"),
                                         ("dawasa", "123"), ("dawasa", "1234567890123")])
def test_bad_numbers_are_invalid(tenant_client, kind, number):
    res = tenant_client.post(URL, {"kind": kind, "number": number}, format="json")
    assert res.status_code == 400 and res.json()["code"] == "invalid_number"


def test_unknown_meter_is_404(tenant_client):
    LocmemBillPayBackend.not_found = {LUKU_METER}
    res = tenant_client.post(URL, {"kind": "luku", "number": LUKU_METER}, format="json")
    assert res.status_code == 404 and res.json()["code"] == "account_not_found"


def test_provider_down_is_503(tenant_client):
    LocmemBillPayBackend.fail_next = True
    res = tenant_client.post(URL, {"kind": "luku", "number": LUKU_METER}, format="json")
    assert res.status_code == 503 and res.json()["code"] == "provider_unavailable"
