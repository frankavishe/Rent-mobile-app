from datetime import timedelta

import pytest
from django.utils import timezone

from listings.models import Listing, ListingMedia
from tests.conftest import make_image

pytestmark = pytest.mark.django_db
URL = "/api/v1/listings/"


def ids(response):
    return [item["id"] for item in response.data["results"]]


def test_only_verified_listings_are_listed(api_client, make_listing):
    verified = [make_listing() for _ in range(3)]
    make_listing(status=Listing.Status.DRAFT)
    make_listing(status=Listing.Status.RENTED)
    response = api_client.get(URL)
    assert response.status_code == 200
    assert response.data["count"] == 3
    assert set(ids(response)) == {l.id for l in verified}


def test_ordered_newest_verified_first(api_client, make_listing):
    now = timezone.now()
    old = make_listing(verified_at=now - timedelta(days=3))
    new = make_listing(verified_at=now)
    mid = make_listing(verified_at=now - timedelta(days=1))
    assert ids(api_client.get(URL)) == [new.id, mid.id, old.id]


def test_page_size_is_20(api_client, make_listing):
    for _ in range(23):
        make_listing()
    first = api_client.get(URL)
    assert len(first.data["results"]) == 20
    assert first.data["next"]
    assert len(api_client.get(URL, {"page": 2}).data["results"]) == 3


def test_filter_by_neighborhood_list(api_client, make_listing, sinza_mori, kinondoni_studio):
    a = make_listing(neighborhood=sinza_mori)
    b = make_listing(neighborhood=kinondoni_studio)
    assert ids(api_client.get(URL, {"neighborhood": "sinza-mori"})) == [a.id]
    both = api_client.get(URL, {"neighborhood": "sinza-mori,kinondoni-studio"})
    assert set(ids(both)) == {a.id, b.id}


def test_filter_by_type_and_rent(api_client, make_listing):
    cheap_master = make_listing(listing_type="master", rent_tsh=120_000)
    pricey_master = make_listing(listing_type="master", rent_tsh=200_000)
    single = make_listing(listing_type="single_room", rent_tsh=80_000)
    assert ids(api_client.get(URL, {"type": "master", "max_rent": 150_000})) == [cheap_master.id]
    r = api_client.get(URL, {"type": "master,single_room", "min_rent": 100_000})
    assert set(ids(r)) == {cheap_master.id, pricey_master.id}
    assert ids(api_client.get(URL, {"max_rent": 90_000})) == [single.id]


def test_min_greater_than_max_is_400(api_client):
    r = api_client.get(URL, {"min_rent": 200_000, "max_rent": 100_000})
    assert r.status_code == 400


def test_card_shape(api_client, make_listing):
    listing = make_listing()
    card = api_client.get(URL).data["results"][0]
    assert card["id"] == listing.id
    assert card["rent_tsh"] == 150_000
    assert card["neighborhood"] == {"slug": "sinza-mori", "name": "Sinza Mori"}
    assert card["landmark"] == "3 mins from Shekilango Rd"
    assert card["thumbnail_url"].startswith("http")
    assert card["has_video"] is False
    assert card["is_favourite"] is False


def test_neighborhoods_with_counts(api_client, make_listing, sinza_mori, kinondoni_studio):
    make_listing(neighborhood=sinza_mori)
    make_listing(neighborhood=sinza_mori, status=Listing.Status.DRAFT)
    r = api_client.get("/api/v1/neighborhoods/")
    assert r.status_code == 200
    counts = {n["slug"]: n["verified_listing_count"] for n in r.data}
    assert counts == {"sinza-mori": 1, "kinondoni-studio": 0}
    assert {"name", "ward", "district", "lat", "lng"} <= set(r.data[0])


# --- Detail (US2) ---

def test_detail_of_verified_listing(api_client, make_listing):
    listing = make_listing(luku_meter="shared", water_tank=True)
    ListingMedia.objects.create(listing=listing, kind="photo", file=make_image("b.jpg"), order=2)
    ListingMedia.objects.create(listing=listing, kind="photo", file=make_image("a.jpg"), order=1)
    r = api_client.get(f"{URL}{listing.id}/")
    assert r.status_code == 200
    assert r.data["luku_meter"] == "shared"
    assert r.data["water_tank"] is True
    assert r.data["amenities"] == ["tiles", "private_toilet"]
    assert [m["order"] for m in r.data["media"]] == [0, 1, 2]
    assert r.data["approx_lat"] == -6.777 and r.data["approx_lng"] == 39.225
    assert r.data["water_source"] == "piped_inside"
    assert r.data["dawasa_water"] is True


@pytest.mark.parametrize(
    "source,dawasa",
    [("piped_inside", True), ("shared_tap", True), ("none", False), ("other", False)],
)
def test_dawasa_water_is_derived_from_water_source(api_client, make_listing, source, dawasa):
    listing = make_listing(water_source=source)
    listing.refresh_from_db()
    assert listing.dawasa_water is dawasa
    r = api_client.get(f"{URL}{listing.id}/")
    assert r.data["water_source"] == source
    assert r.data["dawasa_water"] is dawasa


def test_detail_hides_scout_verification_metadata(api_client, make_listing, staff):
    listing = make_listing(verified_scout=staff, verified_captured_at=timezone.now())
    r = api_client.get(f"{URL}{listing.id}/")
    for key in ("verified_scout", "verified_location", "verified_captured_at"):
        assert key not in r.data


@pytest.mark.parametrize("status", [Listing.Status.DRAFT, Listing.Status.RENTED])
def test_detail_404_for_unavailable(api_client, make_listing, status):
    listing = make_listing(status=status)
    assert api_client.get(f"{URL}{listing.id}/").status_code == 404


def test_detail_404_for_missing(api_client, db):
    assert api_client.get(f"{URL}999999/").status_code == 404
