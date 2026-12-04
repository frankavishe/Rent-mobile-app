import pytest
from django.core.management import call_command

from accounts.models import User
from listings.models import Landlord, Listing, Neighborhood
from scouting.models import LandlordRequest, ScoutSettings
from viewings.models import ViewingBooking, VisitingWindow

pytestmark = pytest.mark.django_db


def counts():
    return {s: Listing.objects.filter(status=s).count() for s in Listing.Status.values}


def assert_scouting_seeded():
    assert LandlordRequest.objects.count() == 3
    assigned = LandlordRequest.objects.filter(status=LandlordRequest.Status.ASSIGNED)
    assert assigned.count() == 1
    assert assigned.get().assigned_scout.phone == "+255711000002"
    assert User.objects.filter(role=User.Role.SCOUT).count() == 1
    assert ScoutSettings.objects.count() == 1


def test_seed_demo_creates_expected_data(api_client):
    call_command("seed_demo")
    assert Neighborhood.objects.count() == 5
    assert counts() == {"verified": 20, "draft": 3, "rented": 1}
    assert all(listing.media.exists() for listing in Listing.objects.all())
    assert api_client.get("/api/v1/listings/").data["count"] == 20
    assert_scouting_seeded()


def test_seed_demo_is_idempotent_and_resets():
    call_command("seed_demo")
    call_command("seed_demo")
    assert counts() == {"verified": 20, "draft": 3, "rented": 1}
    assert_scouting_seeded()
    call_command("seed_demo", reset=True)
    assert counts() == {"verified": 20, "draft": 3, "rented": 1}
    assert Landlord.objects.count() == 4
    assert_scouting_seeded()


def test_seed_demo_reset_restores_scout_role():
    call_command("seed_demo")
    User.objects.filter(phone="+255711000002").update(role=User.Role.TENANT)
    call_command("seed_demo", reset=True)
    assert User.objects.get(phone="+255711000002").role == User.Role.SCOUT


def test_seed_demo_viewing_windows_and_reset_with_bookings():
    from tests.conftest import local_at

    call_command("seed_demo")
    verified = Listing.objects.filter(status="verified")
    assert VisitingWindow.objects.count() == verified.count() * 12
    assert Landlord.objects.filter(caretaker_channel="whatsapp").count() == 1
    tenant = User.objects.create_user("+255713111111", full_name="Demo")
    start = local_at(1, 9)
    ViewingBooking.objects.create(tenant=tenant, listing=verified.first(), starts_at=start, ends_at=start)
    call_command("seed_demo", reset=True)
    assert ViewingBooking.objects.count() == 0
    assert counts() == {"verified": 20, "draft": 3, "rented": 1}
