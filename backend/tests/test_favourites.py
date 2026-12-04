import pytest

from listings.models import Favourite, Listing

pytestmark = pytest.mark.django_db

LIST = "/api/v1/me/favourites/"


def url(listing_id):
    return f"{LIST}{listing_id}/"


def test_auth_required(api_client, make_listing):
    listing = make_listing()
    assert api_client.get(LIST).status_code == 401
    assert api_client.put(url(listing.id)).status_code == 401
    assert api_client.delete(url(listing.id)).status_code == 401


def test_put_creates_then_is_idempotent(tenant_client, tenant, make_listing):
    listing = make_listing()
    assert tenant_client.put(url(listing.id)).status_code == 201
    assert tenant_client.put(url(listing.id)).status_code == 200
    assert Favourite.objects.filter(user=tenant).count() == 1


@pytest.mark.parametrize("status", [Listing.Status.DRAFT, Listing.Status.RENTED])
def test_put_404_for_unverified(tenant_client, make_listing, status):
    listing = make_listing(status=status)
    assert tenant_client.put(url(listing.id)).status_code == 404


def test_put_404_for_missing(tenant_client, db):
    assert tenant_client.put(url(999999)).status_code == 404


def test_delete(tenant_client, tenant, make_listing):
    listing = make_listing()
    Favourite.objects.create(user=tenant, listing=listing)
    assert tenant_client.delete(url(listing.id)).status_code == 204
    assert not Favourite.objects.exists()
    assert tenant_client.delete(url(listing.id)).status_code == 204


def test_list_shows_own_favourites_with_availability(tenant_client, tenant, staff, make_listing):
    available = make_listing(title="Available")
    rented = make_listing(title="Rented", status=Listing.Status.RENTED)
    Favourite.objects.create(user=tenant, listing=available)
    Favourite.objects.create(user=tenant, listing=rented)
    Favourite.objects.create(user=staff, listing=make_listing(title="Someone else's"))

    res = tenant_client.get(LIST)
    assert res.status_code == 200
    assert res.data["count"] == 2
    by_title = {r["listing"]["title"]: r for r in res.data["results"]}
    assert set(by_title) == {"Available", "Rented"}
    assert by_title["Available"]["available"] is True
    assert by_title["Rented"]["available"] is False
    assert by_title["Rented"]["listing"]["is_favourite"] is True
    assert "media" not in by_title["Rented"]["listing"]


def test_feed_and_detail_flag_favourites(tenant_client, tenant, make_listing):
    fav = make_listing()
    other = make_listing()
    Favourite.objects.create(user=tenant, listing=fav)
    flags = {r["id"]: r["is_favourite"] for r in tenant_client.get("/api/v1/listings/").data["results"]}
    assert flags == {fav.id: True, other.id: False}
    assert tenant_client.get(f"/api/v1/listings/{fav.id}/").data["is_favourite"] is True


def test_anonymous_feed_never_favourite(api_client, tenant, make_listing):
    listing = make_listing()
    Favourite.objects.create(user=tenant, listing=listing)
    assert api_client.get(f"/api/v1/listings/{listing.id}/").data["is_favourite"] is False
