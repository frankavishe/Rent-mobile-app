"""GET /api/v1/signs/<code>/ (contracts/api.md, US1/US3)."""
import pytest

from signs.models import GateSign, SignScan

PRIVATE_KEYS = {
    "landlord", "phone", "caretaker_phone", "location", "verified_location", "verified_scout",
    "verified_by", "full_name",
}


def _keys(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from _keys(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _keys(v)


@pytest.fixture
def listing(make_listing):
    return make_listing(title="Master room near Shekilango")


def test_available_sign_resolves_without_auth(api_client, listing, gate_sign):
    gate_sign(listing)
    res = api_client.get("/api/v1/signs/ABCDEFGH/")
    assert res.status_code == 200
    body = res.json()
    assert body == {"code": "ABCD-EFGH", "state": "available", "listing_id": listing.pk, "suggestions": []}
    assert not PRIVATE_KEYS & set(_keys(body))


def test_resolve_without_scan_counts_nothing(api_client, listing, gate_sign):
    sign = gate_sign(listing)
    api_client.get("/api/v1/signs/ABCDEFGH/")
    sign.refresh_from_db()
    assert sign.scan_count == 0
    assert not SignScan.objects.exists()


def test_scan_flag_counts_one_app_scan(api_client, listing, gate_sign):
    sign = gate_sign(listing)
    api_client.get("/api/v1/signs/ABCDEFGH/?scan=1")
    sign.refresh_from_db()
    assert sign.scan_count == 1
    assert sign.last_scan_at is not None
    scan = SignScan.objects.get()
    assert scan.sign == sign and scan.via == "app"


@pytest.mark.parametrize("raw", ["abcdefgh", "ABCD-EFGH", "abcd-efgh"])
def test_code_is_case_and_dash_insensitive(api_client, listing, gate_sign, raw):
    gate_sign(listing)
    assert api_client.get(f"/api/v1/signs/{raw}/").json()["state"] == "available"


def test_unknown_code_is_404(api_client, db):
    res = api_client.get("/api/v1/signs/ZZZZZZZZ/?scan=1")
    assert res.status_code == 404
    assert res.json()["code"] == "sign_not_found"
    assert not SignScan.objects.exists()


def test_rented_listing_is_unavailable_with_suggestions(
    api_client, make_listing, listing, gate_sign, kinondoni_studio
):
    gate_sign(listing)
    near = [make_listing(title=f"Nearby {i}") for i in range(4)]
    make_listing(title="Far away", neighborhood=kinondoni_studio)
    make_listing(title="Draft nearby", status="draft")
    listing.mark_rented()
    body = api_client.get("/api/v1/signs/ABCDEFGH/").json()
    assert body["state"] == "unavailable"
    assert body["listing_id"] is None
    ids = [s["id"] for s in body["suggestions"]]
    assert len(ids) == 3
    assert set(ids) <= {n.pk for n in near}
    assert listing.pk not in ids
    assert not PRIVATE_KEYS & set(_keys(body))


def test_unpublished_listing_is_unavailable(api_client, listing, gate_sign):
    gate_sign(listing)
    listing.unpublish()
    body = api_client.get("/api/v1/signs/ABCDEFGH/").json()
    assert body["state"] == "unavailable"
    assert body["suggestions"] == []


def test_revoked_sign(api_client, listing, gate_sign):
    sign = gate_sign(listing, status=GateSign.Status.REVOKED)
    body = api_client.get("/api/v1/signs/ABCDEFGH/?scan=1").json()
    assert body["state"] == "revoked"
    assert body["listing_id"] is None
    sign.refresh_from_db()
    assert sign.scan_count == 1  # revoked signs still count (US2 AS4)


def test_reverified_listing_is_available_again(api_client, listing, gate_sign, staff):
    gate_sign(listing)
    listing.mark_rented()
    assert api_client.get("/api/v1/signs/ABCDEFGH/").json()["state"] == "unavailable"
    listing.mark_verified(staff)
    assert api_client.get("/api/v1/signs/ABCDEFGH/").json()["state"] == "available"
