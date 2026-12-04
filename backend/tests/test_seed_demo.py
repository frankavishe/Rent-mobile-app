import pytest
from django.core.management import call_command

from listings.models import Landlord, Listing, Neighborhood

pytestmark = pytest.mark.django_db


def counts():
    return {s: Listing.objects.filter(status=s).count() for s in Listing.Status.values}


def test_seed_demo_creates_expected_data(api_client):
    call_command("seed_demo")
    assert Neighborhood.objects.count() == 5
    assert counts() == {"verified": 20, "draft": 3, "rented": 1}
    assert all(listing.media.exists() for listing in Listing.objects.all())
    assert api_client.get("/api/v1/listings/").data["count"] == 20


def test_seed_demo_is_idempotent_and_resets():
    call_command("seed_demo")
    call_command("seed_demo")
    assert counts() == {"verified": 20, "draft": 3, "rented": 1}
    call_command("seed_demo", reset=True)
    assert counts() == {"verified": 20, "draft": 3, "rented": 1}
    assert Landlord.objects.count() == 4
