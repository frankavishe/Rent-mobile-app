"""Constitution II: landlord data and exact coordinates never reach tenants."""
import json

import pytest

pytestmark = pytest.mark.django_db

FORBIDDEN_KEYS = {
    "landlord", "location", "caretaker_name", "caretaker_phone",
    # Phase 2: verification metadata and scouting data stay private.
    "verified_location", "verified_scout", "verified_captured_at", "pin", "contact_phone",
    "consent", "visit", "scout_visit", "assigned_scout", "requester",
}


def walk_keys(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from walk_keys(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk_keys(v)


def assert_private(payload, landlord):
    body = json.dumps(payload)
    assert not FORBIDDEN_KEYS & set(walk_keys(payload))
    assert landlord.full_name not in body
    assert landlord.phone not in body
    assert landlord.phone[4:] not in body
    assert "6.776543" not in body and "39.224987" not in body


def test_list_is_private(api_client, make_listing, landlord):
    make_listing()
    assert_private(api_client.get("/api/v1/listings/").data, landlord)


def test_detail_is_private(api_client, make_listing, landlord):
    listing = make_listing()
    assert_private(api_client.get(f"/api/v1/listings/{listing.id}/").data, landlord)


def test_approx_coordinates_have_at_most_3_decimals(api_client, make_listing):
    listing = make_listing()
    data = api_client.get(f"/api/v1/listings/{listing.id}/").data
    for key in ("approx_lat", "approx_lng"):
        assert len(str(data[key]).split(".")[1]) <= 3


def test_favourites_are_private(tenant_client, tenant, make_listing, landlord):
    from listings.models import Favourite

    Favourite.objects.create(user=tenant, listing=make_listing())
    Favourite.objects.create(user=tenant, listing=make_listing(status="rented"))
    assert_private(tenant_client.get("/api/v1/me/favourites/").data, landlord)


def test_scouting_data_never_reaches_tenants(
    tenant_client, tenant, make_listing, make_request, landlord, scout
):
    """Constitution II: a scouted listing and an open request leak nothing to tenant endpoints."""
    from django.contrib.gis.geos import Point
    from django.utils import timezone

    from listings.models import Favourite

    listing = make_listing(
        verified_scout=scout,
        verified_location=Point(39.224911, -6.776422),
        verified_captured_at=timezone.now(),
    )
    make_request(requester=tenant, scout=scout, contact_phone="+255765432109")
    Favourite.objects.create(user=tenant, listing=listing)

    responses = [
        tenant_client.get("/api/v1/listings/").data,
        tenant_client.get(f"/api/v1/listings/{listing.id}/").data,
        tenant_client.get("/api/v1/me/favourites/").data,
        tenant_client.get("/api/v1/neighborhoods/").data,
    ]
    for payload in responses:
        assert_private(payload, landlord)
        body = json.dumps(payload, default=str)
        assert "+255765432109" not in body and "765432109" not in body
        assert scout.phone not in body
        assert "6.776422" not in body and "39.224911" not in body
        assert "6.7766" not in body  # request pin never echoed
