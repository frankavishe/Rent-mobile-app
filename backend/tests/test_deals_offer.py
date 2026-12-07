"""US1: take the room and the staff offer (deals research R9/R10)."""
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from accounts.sms import LocmemSmsBackend
from deals import services
from deals.models import Deal, DealSettings, Lease
from deposits.models import RentCredit

from .conftest import offer

pytestmark = pytest.mark.usefixtures("run_commits")


@pytest.mark.django_db
def test_take_room_from_attended_booking(named_client, attended_booking):
    res = named_client.post("/api/v1/me/deals/", {"booking": attended_booking.pk}, format="json")
    assert res.status_code == 201, res.content
    body = res.json()
    assert body["status"] == "requested"
    assert body["total_tsh"] is None and body["lease"] is None
    assert body["reference"].startswith("DL-")


@pytest.mark.django_db
def test_take_room_refused_without_attended_viewing(named_client, paid_booking):
    res = named_client.post("/api/v1/me/deals/", {"booking": paid_booking.pk}, format="json")
    assert res.status_code == 400
    assert res.json()["code"] == "not_attended"


@pytest.mark.django_db
def test_take_room_refused_for_other_tenants_booking(api_client, attended_booking):
    from accounts.models import User

    other = User.objects.create_user("+255713000111", full_name="Juma Ali")
    api_client.force_authenticate(other)
    res = api_client.post("/api/v1/me/deals/", {"booking": attended_booking.pk}, format="json")
    assert res.status_code == 400
    assert res.json()["code"] == "not_attended"


@pytest.mark.django_db
def test_take_room_refused_when_listing_not_verified(named_client, attended_booking):
    attended_booking.listing.mark_rented()
    res = named_client.post("/api/v1/me/deals/", {"booking": attended_booking.pk}, format="json")
    assert res.json()["code"] == "not_attended"


@pytest.mark.django_db
def test_second_open_deal_refused(named_client, attended_booking):
    assert named_client.post("/api/v1/me/deals/", {"booking": attended_booking.pk}, format="json").status_code == 201
    res = named_client.post("/api/v1/me/deals/", {"booking": attended_booking.pk}, format="json")
    assert res.status_code == 409
    assert res.json()["code"] == "deal_exists"


@pytest.mark.django_db
def test_offer_amounts_and_credit(requested_deal, staff):
    deal = offer(requested_deal, staff, months=6, rent=150_000)
    assert deal.status == "offered"
    assert deal.commission_tsh == 37_500  # 25% of one month
    assert deal.credit_tsh == 5_000
    assert deal.total_tsh == 150_000 * 6 + 37_500 - 5_000
    assert deal.landlord_payout_tsh == 900_000
    assert deal.offer_expires_at - deal.offered_at == timedelta(hours=48)
    credit = RentCredit.objects.get()
    assert credit.deal_id == deal.pk and credit.used_at is None
    lease = Lease.objects.get(deal=deal)
    assert "Mzee Juma Bakari" in lease.body_sw and "Asha Mwinyi" in lease.body_en
    assert "TSh 150,000" in lease.body_en and len(lease.terms_hash) == 64
    assert any("TSh 932,500" in body for _, body in LocmemSmsBackend.outbox)


@pytest.mark.django_db
def test_commission_rounding_and_flat_mode():
    s = DealSettings.current()
    assert s.commission_for(250_000) == 62_500
    assert s.commission_for(250_001) == 62_500
    assert s.commission_for(250_002) == 62_501  # 62,500.5 rounds half up
    s.commission_mode = "flat"
    s.save()
    assert DealSettings.current().commission_for(250_000) == 30_000


@pytest.mark.django_db
@pytest.mark.parametrize("field,value", [
    ("commission_percent", 24), ("commission_percent", 31),
    ("commission_flat_tsh", 19_999), ("commission_flat_tsh", 50_001),
])
def test_commission_settings_ranges(field, value):
    s = DealSettings.current()
    setattr(s, field, value)
    with pytest.raises(ValidationError):
        s.full_clean()


@pytest.mark.django_db
def test_settings_change_does_not_touch_issued_offer(offered_deal):
    before = offered_deal.total_tsh
    s = DealSettings.current()
    s.commission_mode = "flat"
    s.save()
    offered_deal.refresh_from_db()
    assert offered_deal.total_tsh == before


@pytest.mark.django_db
def test_credit_on_another_listing_is_not_applied(requested_deal, staff, make_listing):
    RentCredit.objects.update(listing=make_listing(title="Other room"))
    deal = offer(requested_deal, staff)
    assert deal.credit_tsh == 0


@pytest.mark.django_db
def test_months_out_of_range_refused(requested_deal, staff):
    with pytest.raises(services.DealActionRefused):
        offer(requested_deal, staff, months=13)


@pytest.mark.django_db
def test_offer_expiry_releases_credit_and_voids_lease(offered_deal):
    later = offered_deal.offer_expires_at + timedelta(minutes=1)
    assert services.process_deadlines(now=later) == (1, 0)
    assert services.process_deadlines(now=later) == (0, 0)
    offered_deal.refresh_from_db()
    assert offered_deal.status == "expired"
    assert RentCredit.objects.get().deal_id is None
    assert Lease.objects.get(deal=offered_deal).status == "void"


@pytest.mark.django_db
def test_process_deals_command(offered_deal):
    from io import StringIO

    from django.core.management import call_command

    Deal.objects.filter(pk=offered_deal.pk).update(offer_expires_at=timezone.now() - timedelta(minutes=1))
    out = StringIO()
    call_command("process_deals", stdout=out)
    assert "Expired 1 offer(s)" in out.getvalue()
