import pytest
from django.core.management import call_command
from django.utils import timezone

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
    assert counts() == {"verified": 19, "draft": 3, "rented": 2}
    assert all(listing.media.exists() for listing in Listing.objects.all())
    assert api_client.get("/api/v1/listings/").data["count"] == 19
    assert_scouting_seeded()


def test_seed_demo_is_idempotent_and_resets():
    call_command("seed_demo")
    call_command("seed_demo")
    assert counts() == {"verified": 19, "draft": 3, "rented": 2}
    assert_scouting_seeded()
    call_command("seed_demo", reset=True)
    assert counts() == {"verified": 19, "draft": 3, "rented": 2}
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
    assert VisitingWindow.objects.count() == 20 * 12  # windows stay on the listing rented in Phase 6
    assert Landlord.objects.filter(caretaker_channel="whatsapp").count() == 1
    tenant = User.objects.create_user("+255713111111", full_name="Demo")
    start = local_at(1, 9)
    ViewingBooking.objects.create(tenant=tenant, listing=verified.first(), starts_at=start, ends_at=start)
    call_command("seed_demo", reset=True)
    assert not ViewingBooking.objects.filter(tenant=tenant).exists()
    assert counts() == {"verified": 19, "draft": 3, "rented": 2}


def test_seed_demo_deposits_and_reset_with_payments():
    from deposits.models import Deposit, PaymentAttempt, RentCredit

    call_command("seed_demo")
    tenant = User.objects.get(phone="+255700000097")
    assert sorted(Deposit.objects.filter(tenant=tenant).values_list("status", flat=True)) == ["credited", "held"]
    assert RentCredit.objects.get().amount_tsh == 5000
    assert PaymentAttempt.objects.count() == 2
    held = Deposit.objects.get(status="held")
    assert held.booking.status == "confirmed" and held.booking.starts_at > timezone.now()
    call_command("seed_demo", reset=True)
    assert Deposit.objects.count() == 2 and RentCredit.objects.count() == 1
    assert counts() == {"verified": 19, "draft": 3, "rented": 2}


def test_seed_demo_deals_and_reset():
    from deals.models import Deal, LandlordPayoutAccount
    from deposits.models import RentCredit

    call_command("seed_demo")
    deal = Deal.objects.get(status="offered")  # the other demo deal is the closed, managed one
    assert deal.status == "offered" and deal.tenant.phone == "+255700000097"
    assert deal.credit_tsh == 5000 and RentCredit.objects.get().deal == deal
    assert LandlordPayoutAccount.objects.count() == Landlord.objects.count()
    call_command("seed_demo", reset=True)
    assert Deal.objects.count() == 2 and RentCredit.objects.get().deal == Deal.objects.get(status="offered")
    assert counts() == {"verified": 19, "draft": 3, "rented": 2}


def test_seed_demo_signs_and_rent_and_reset(client):
    from django.utils import timezone

    from rent.models import ManagedTenancy
    from signs.models import GateSign

    call_command("seed_demo")
    sign = GateSign.objects.get()
    assert sign.status == "active" and sign.listing.status == "verified"
    assert client.get(f"/s/{sign.code}").status_code == 200
    tenancy = ManagedTenancy.objects.get()
    assert tenancy.status == "active" and tenancy.deal.status == "closed"
    assert tenancy.deal.tenant.phone == "+255700000097"
    assert tenancy.deal.listing.status == "rented"
    oldest = tenancy.months.order_by("period_index").first()
    assert (timezone.localdate() - oldest.due_date).days == 8
    assert tenancy.months.count() >= 3
    call_command("seed_demo", reset=True)
    assert GateSign.objects.count() == 1 and ManagedTenancy.objects.count() == 1
    assert counts() == {"verified": 19, "draft": 3, "rented": 2}
