"""User journeys against the running stack seeded with `seed_demo`."""

from conftest import (
    API,
    BASE_URL,
    DEMO_TENANT,
    latest_collect_request,
    login,
    manage_shell,
    post_callback,
    random_phone,
    settle,
)

PRIVATE_KEYS = {"landlord", "location", "verified_location", "verified_scout"}


def _first_listings(client) -> list[dict]:
    r = client.get(f"{API}/listings/")
    assert r.status_code == 200, r.text
    results = r.json()["results"]
    assert results, "seed_demo should leave verified listings"
    return results


def test_browse_listings_hides_private_fields(client):
    listings = _first_listings(client)
    for card in listings:
        assert not PRIVATE_KEYS & card.keys()

    detail = client.get(f"{API}/listings/{listings[0]['id']}/")
    assert detail.status_code == 200, detail.text
    assert not PRIVATE_KEYS & detail.json().keys()

    assert client.get(f"{API}/listings/999999/").status_code == 404


def test_new_tenant_books_pays_and_cancels_a_viewing(client):
    phone = random_phone()
    login(client, phone)
    r = client.patch(f"{API}/me/", json={"full_name": "E2E Tenant"})
    assert r.status_code == 200, r.text

    listing_id, slot, deposit_tsh = None, None, None
    for card in _first_listings(client):
        r = client.get(f"{API}/listings/{card['id']}/viewing-slots/")
        assert r.status_code == 200, r.text
        body = r.json()
        free = [s for day in body["days"] for s in day["slots"]]
        if free:
            listing_id, slot, deposit_tsh = card["id"], free[0], body["deposit_amount_tsh"]
            break
    assert listing_id, "no free viewing slot on any seeded listing"

    r = client.post(f"{API}/viewings/", json={
        "listing": listing_id, "starts_at": slot["starts_at"], "provider": "mpesa", "payer_phone": phone,
    })
    assert r.status_code == 201, r.text
    booking = r.json()
    assert booking["status"] == "awaiting_payment"
    assert booking["deposit"]["status"] == "awaiting_payment"

    request_id = latest_collect_request(phone)
    r = settle(client, request_id, deposit_tsh)
    assert r.status_code == 200, r.text
    assert r.json()["result"] == "applied"
    assert settle(client, request_id, deposit_tsh).json()["result"] == "duplicate"

    r = client.get(f"{API}/me/viewings/{booking['id']}/")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "confirmed"
    assert r.json()["deposit"]["status"] == "held"

    r = client.post(f"{API}/me/viewings/{booking['id']}/cancel/")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "cancelled_tenant"
    assert r.json()["deposit"]["status"] == "refund_in_progress"


def test_callback_rejects_bad_signature(client):
    r = post_callback(client, {"request_id": "x", "status": "succeeded", "amount_tsh": 1}, secret="wrong")
    assert r.status_code == 403
    assert r.json()["code"] == "bad_signature"


def test_gate_sign_resolves_in_app_and_web(client):
    code = manage_shell(
        "from signs.models import GateSign; print(GateSign.objects.filter(status='active').latest('id').code)"
    ).splitlines()[-1]

    r = client.get(f"{API}/signs/{code}/")
    assert r.status_code == 200, r.text
    assert r.json()["state"] == "available"
    assert r.json()["listing_id"]

    page = client.get(f"{BASE_URL}/s/{code}", headers={"Accept": "text/html"})
    assert page.status_code == 200
    assert "text/html" in page.headers["Content-Type"]
    assert "no-store" in page.headers.get("Cache-Control", "")

    assert client.get(f"{API}/signs/ZZZZZZZZ/").status_code == 404


def test_demo_tenant_sees_overdue_rent(client):
    login(client, DEMO_TENANT)
    r = client.get(f"{API}/me/rent/")
    assert r.status_code == 200, r.text
    tenancies = r.json()["results"]
    assert tenancies, "seed_demo should create a managed tenancy"
    month = tenancies[0]["next_month"]
    assert month["display_status"] == "overdue"
    assert month["days_late"] >= 8
    assert "fee_percent" not in tenancies[0]
