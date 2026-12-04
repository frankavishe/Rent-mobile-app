"""US5: scout payout ledger and earnings (T051)."""
import pytest
from rest_framework.test import APIClient

from listings.models import Listing
from scouting import services
from scouting.models import LandlordConsent, ScoutPayout, ScoutSettings, ScoutVisit

from tests.conftest import visit_payload

pytestmark = pytest.mark.django_db

EARNINGS = "/api/v1/scout/earnings/"
PAYOUTS = "/admin/scouting/scoutpayout/"


@pytest.fixture
def staff_client(client, staff):
    client.force_login(staff)
    return client


@pytest.fixture
def approve(scout_client, make_request, scout, staff, sinza_mori):
    """Assign, consent, submit and approve a fresh request; returns the payout entry."""

    def _approve(by_scout=None, client=None):
        by_scout = by_scout or scout
        client = client or scout_client
        req = make_request(scout=by_scout)
        LandlordConsent.objects.create(
            request=req, method=LandlordConsent.Method.SMS, phone=req.contact_phone,
            collected_by=by_scout, collected_at=req.created_at, consent_text_version="v1",
        )
        res = client.post(f"/api/v1/scout/assignments/{req.pk}/visit/", visit_payload(), format="multipart")
        assert res.status_code == 201, res.data
        visit = ScoutVisit.objects.get(request=req)
        services.approve_visit(visit, staff)
        return ScoutPayout.objects.get(listing=visit.listing)

    return _approve


def test_approval_creates_one_pending_entry_at_current_rate(approve, scout):
    entry = approve()
    assert entry.scout == scout
    assert entry.amount_tsh == 4000
    assert entry.status == ScoutPayout.Status.PENDING
    assert ScoutPayout.objects.count() == 1


def test_reapproval_keeps_one_entry(approve, staff):
    entry = approve()
    listing = Listing.objects.get(pk=entry.listing_id)
    listing.unpublish()
    services.approve_visit(listing.scout_visit, staff)
    assert ScoutPayout.objects.filter(listing=listing).count() == 1


def test_rate_change_affects_only_new_entries(approve):
    first = approve()
    settings_row = ScoutSettings.current()
    settings_row.payout_rate_tsh = 5000
    settings_row.save()
    second = approve()
    first.refresh_from_db()
    assert first.amount_tsh == 4000
    assert second.amount_tsh == 5000


def test_mark_paid_via_admin(staff_client, staff, approve):
    entry = approve()
    staff_client.post(PAYOUTS, {"action": "action_mark_paid", "_selected_action": [entry.pk]})
    entry.refresh_from_db()
    assert entry.status == ScoutPayout.Status.PAID
    assert entry.paid_by == staff and entry.paid_at is not None


def test_revert_requires_reason(staff_client, staff, approve):
    entry = approve()
    services.mark_paid([entry], staff)

    res = staff_client.post(PAYOUTS, {"action": "action_revert", "_selected_action": [entry.pk]})
    assert res.status_code == 200 and b"reason" in res.content
    entry.refresh_from_db()
    assert entry.status == ScoutPayout.Status.PAID

    with pytest.raises(services.ReviewRefused):
        services.revert_payout(entry, staff, "")

    staff_client.post(PAYOUTS, {
        "action": "action_revert", "_selected_action": [entry.pk], "apply": "1", "reason": "Wrong number",
    })
    entry.refresh_from_db()
    assert entry.status == ScoutPayout.Status.PENDING
    assert entry.paid_at is None and entry.paid_by is None
    assert entry.reverted_reason == "Wrong number"


def test_revert_refused_for_pending(staff, approve):
    entry = approve()
    with pytest.raises(services.ReviewRefused):
        services.revert_payout(entry, staff, "No")


def test_earnings_only_mine_with_totals_across_pages(approve, scout_client, other_scout, staff):
    other_client = APIClient()
    other_client.force_authenticate(other_scout)
    entries = [approve() for _ in range(21)]
    approve(by_scout=other_scout, client=other_client)
    services.mark_paid(entries[:2], staff)

    res = scout_client.get(EARNINGS)
    assert res.status_code == 200
    assert res.data["count"] == 21
    assert len(res.data["results"]) == 20
    assert res.data["next"] is not None
    assert res.data["paid_total_tsh"] == 8000
    assert res.data["pending_total_tsh"] == 19 * 4000
    item = res.data["results"][0]
    assert set(item) == {"id", "listing_title", "amount_tsh", "status", "created_at", "paid_at"}
    assert item["listing_title"] == "Master room, Sinza Mori"
    mine = {e.pk for e in entries}
    assert {i["id"] for i in res.data["results"]} <= mine


def test_earnings_empty(scout_client):
    res = scout_client.get(EARNINGS)
    assert res.status_code == 200
    assert res.data["pending_total_tsh"] == 0 and res.data["paid_total_tsh"] == 0
    assert res.data["results"] == []


@pytest.mark.parametrize("who", ["tenant", "staff"])
def test_non_scouts_get_403(who, tenant, staff):
    client = APIClient()
    client.force_authenticate(tenant if who == "tenant" else staff)
    res = client.get(EARNINGS)
    assert res.status_code == 403 and res.data["code"] == "not_scout"


def test_payout_and_settings_admin_pages(staff_client, approve):
    entry = approve()
    assert staff_client.get(PAYOUTS).status_code == 200
    assert staff_client.get(f"{PAYOUTS}{entry.pk}/change/").status_code == 200
    assert staff_client.get(f"{PAYOUTS}add/").status_code == 403
    res = staff_client.get("/admin/scouting/scoutsettings/")
    assert res.status_code == 302 and res["Location"].endswith("/scoutsettings/1/change/")
    assert staff_client.get("/admin/scouting/scoutsettings/1/change/").status_code == 200
