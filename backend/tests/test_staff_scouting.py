"""US2: staff scouting API — requests, visit review, consent slips, payouts (T068)."""

import threading

import pytest
from django.db import connection
from rest_framework.test import APIClient

from accounts.models import User
from listings.models import Listing
from scouting.models import LandlordConsent, LandlordRequest, ScoutPayout, ScoutVisit
from staff.models import StaffAction
from tests.conftest import (
    REQUEST_PIN,
    make_image,
    offset_point,
    staff_post,
    staff_token,
    visit_payload,
)

pytestmark = pytest.mark.django_db

BASE = "/api/v1/staff/scouting"


def submit(scout_client, request_id, **kwargs):
    res = scout_client.post(
        f"/api/v1/scout/assignments/{request_id}/visit/", visit_payload(**kwargs), format="multipart"
    )
    assert res.status_code in (200, 201), res.data
    return ScoutVisit.objects.get(request_id=request_id)


@pytest.fixture
def submitted_visit(scout_client, assigned_request, sms_consent):
    return submit(scout_client, assigned_request.pk, capture=offset_point(REQUEST_PIN, north_m=40))


@pytest.fixture
def slip_visit(scout_client, assigned_request):
    return submit(scout_client, assigned_request.pk, consent_slip=make_image("slip.jpg"))


# --- Requests ------------------------------------------------------------------------------------


def test_request_list_and_detail_carry_the_pin(staff_client, make_request):
    req = make_request(possible_duplicate=True)
    res = staff_client.get(f"{BASE}/requests/?possible_duplicate=true")
    assert res.status_code == 200 and res.data["count"] == 1
    detail = staff_client.get(f"{BASE}/requests/{req.pk}/").data
    assert detail["pin"] == {"lat": round(REQUEST_PIN.y, 6), "lng": round(REQUEST_PIN.x, 6)}
    assert detail["contact_phone"] == req.contact_phone
    assert set(detail["allowed_actions"]) == {"assign", "close_rejected"}


def test_assign_scout(staff_client, make_request, scout):
    req = make_request()
    res, action = staff_post(staff_client, f"scouting/requests/{req.pk}/assign/", {"scout": scout.pk})
    assert res.status_code == 200, res.data
    assert res.data["status"] == "assigned"
    assert res.data["assigned_scout"]["id"] == scout.pk
    req.refresh_from_db()
    assert req.assigned_at is not None
    assert action.action == "scouting.assign"
    assert action.changes["status"] == ["new", "assigned"]
    assert res["X-Staff-Action"] == str(action.pk)


def test_assign_non_scout_is_refused(staff_client, make_request, tenant):
    req = make_request()
    res, action = staff_post(staff_client, f"scouting/requests/{req.pk}/assign/", {"scout": tenant.pk})
    assert res.status_code == 400 and res.data["code"] == "not_scout"
    res, _ = staff_post(staff_client, f"scouting/requests/{req.pk}/assign/", {"scout": 999999})
    assert res.status_code == 400 and res.data["code"] == "not_scout"
    assert action is None
    req.refresh_from_db()
    assert req.status == LandlordRequest.Status.NEW and req.assigned_scout is None


def test_assign_submitted_request_is_conflict(staff_client, submitted_visit, other_scout):
    req = submitted_visit.request
    res, _ = staff_post(staff_client, f"scouting/requests/{req.pk}/assign/", {"scout": other_scout.pk})
    assert res.status_code == 409 and res.data["status"] == "submitted"


def test_close_needs_a_reason(staff_client, make_request):
    req = make_request()
    res, action = staff_post(staff_client, f"scouting/requests/{req.pk}/close-rejected/", {"reason": " "})
    assert res.status_code == 400 and res.data["code"] == "reason_required"
    assert action is None
    res, action = staff_post(
        staff_client, f"scouting/requests/{req.pk}/close-rejected/", {"reason": "Landlord withdrew"}
    )
    assert res.status_code == 200 and res.data["closed"] is True
    assert action.reason == "Landlord withdrew"
    assert res.data["allowed_actions"] == []


# --- Visits --------------------------------------------------------------------------------------


def test_visit_detail(staff_client, submitted_visit):
    res = staff_client.get(f"{BASE}/visits/{submitted_visit.pk}/")
    assert res.status_code == 200
    data = res.data
    assert data["distance_m"] == submitted_visit.distance_m
    assert data["capture_point"] and data["pin"]
    assert data["checklist"]["rent_tsh"] == 180000
    assert data["consent"]["method"] == "sms" and data["consent"]["slip_available"] is False
    assert {m["kind"] for m in data["media"]} == {"video", "photo"}
    assert set(data["allowed_actions"]) == {"approve", "reject"}
    listed = staff_client.get(f"{BASE}/visits/?status=submitted&mismatch=false").data
    assert listed["count"] == 1


def test_approve_verifies_and_creates_payout(staff_client, staff_user, scout, submitted_visit):
    res, action = staff_post(staff_client, f"scouting/visits/{submitted_visit.pk}/approve/")
    assert res.status_code == 200, res.data
    assert res.data["status"] == "approved"
    listing = Listing.objects.get(pk=submitted_visit.listing_id)
    assert listing.status == Listing.Status.VERIFIED
    assert listing.verified_by == staff_user and listing.verified_scout == scout
    payout = ScoutPayout.objects.get(listing=listing)
    assert payout.status == ScoutPayout.Status.PENDING and payout.scout == scout
    assert action.action == "scouting.approve"
    assert action.changes == {"status": ["submitted", "approved"]}


def test_reject_needs_a_reason(staff_client, submitted_visit):
    path = f"scouting/visits/{submitted_visit.pk}/reject/"
    res, action = staff_post(staff_client, path, {})
    assert res.status_code == 400 and res.data["code"] == "reason_required" and action is None
    res, action = staff_post(staff_client, path, {"reason": "Video too dark"})
    assert res.status_code == 200 and res.data["status"] == "rejected"
    assert res.data["rejection_reason"] == "Video too dark"
    assert action.reason == "Video too dark"


def test_approve_without_confirmed_slip_is_refused_then_confirm(staff_client, slip_visit):
    data = staff_client.get(f"{BASE}/visits/{slip_visit.pk}/").data
    assert data["consent"]["needs_confirmation"] is True
    assert "approve" not in data["allowed_actions"] and "confirm_consent" in data["allowed_actions"]
    res, _ = staff_post(staff_client, f"scouting/visits/{slip_visit.pk}/approve/")
    assert res.status_code == 409

    consent_id = data["consent"]["consent_id"]
    res, action = staff_post(staff_client, f"scouting/consents/{consent_id}/confirm/")
    assert res.status_code == 200, res.data
    assert res.data["id"] == slip_visit.pk and res.data["consent"]["needs_confirmation"] is False
    assert "approve" in res.data["allowed_actions"]
    assert action.object_type == "scouting.landlordconsent"
    res, _ = staff_post(staff_client, f"scouting/visits/{slip_visit.pk}/approve/")
    assert res.status_code == 200


def test_slip_streams_with_no_store(staff_client, slip_visit):
    consent = LandlordConsent.objects.get(request=slip_visit.request)
    res = staff_client.get(f"{BASE}/consents/{consent.pk}/slip/")
    assert res.status_code == 200
    assert res["Cache-Control"] == "no-store, private"
    assert res["X-Content-Type-Options"] == "nosniff"
    assert res["Content-Disposition"] == "inline"
    assert b"".join(res.streaming_content)[:2] == b"\xff\xd8"  # a JPEG
    assert APIClient().get(f"{BASE}/consents/{consent.pk}/slip/").status_code == 401


def test_slip_404_without_a_slip(staff_client, submitted_visit, sms_consent):
    assert staff_client.get(f"{BASE}/consents/{sms_consent.pk}/slip/").status_code == 404


# --- Payouts -------------------------------------------------------------------------------------


@pytest.fixture
def payouts(make_listing, scout):
    return [
        ScoutPayout.objects.create(scout=scout, listing=make_listing(), amount_tsh=4000)
        for _ in range(3)
    ]


def test_mark_paid_in_bulk_writes_one_audit_row_each(staff_client, payouts):
    before = StaffAction.objects.count()
    ids = [p.pk for p in payouts[:2]]
    res = staff_client.post(f"{BASE}/payouts/mark-paid/", {"ids": [*ids, 999999]}, format="json")
    assert res.status_code == 200, res.data
    assert [p["id"] for p in res.data["updated"]] == ids
    assert res.data["skipped"] == [999999]
    assert StaffAction.objects.count() == before + 2
    assert set(StaffAction.objects.filter(action="scouting.payout_mark_paid")
               .values_list("object_id", flat=True)) == {str(i) for i in ids}
    assert ScoutPayout.objects.filter(status="paid").count() == 2
    # Already paid → skipped, no new audit rows.
    res = staff_client.post(f"{BASE}/payouts/mark-paid/", {"ids": ids}, format="json")
    assert res.data["updated"] == [] and StaffAction.objects.count() == before + 2


def test_mark_paid_needs_ids(staff_client):
    res = staff_client.post(f"{BASE}/payouts/mark-paid/", {"ids": []}, format="json")
    assert res.status_code == 400


def test_revert_needs_a_reason(staff_client, payouts):
    payout = payouts[0]
    staff_client.post(f"{BASE}/payouts/mark-paid/", {"ids": [payout.pk]}, format="json")
    res, action = staff_post(staff_client, f"scouting/payouts/{payout.pk}/revert/", {"reason": ""})
    assert res.status_code == 400 and res.data["code"] == "reason_required" and action is None
    res, action = staff_post(staff_client, f"scouting/payouts/{payout.pk}/revert/", {"reason": "Wrong scout"})
    assert res.status_code == 200 and res.data["status"] == "pending"
    assert action.changes == {"status": ["paid", "pending"]}
    res, _ = staff_post(staff_client, f"scouting/payouts/{payout.pk}/revert/", {"reason": "Again"})
    assert res.status_code == 409


def test_people_list_filters_scouts(staff_client, scout, tenant):
    res = staff_client.get("/api/v1/staff/people/users/?role=scout&is_active=true")
    assert res.status_code == 200
    assert [u["id"] for u in res.data["results"]] == [scout.pk]


# --- Concurrency ---------------------------------------------------------------------------------


@pytest.mark.django_db(transaction=True)
def test_concurrent_approve_one_wins(scout, assigned_request, sms_consent):
    scout_api = APIClient()
    scout_api.force_authenticate(scout)
    visit = submit(scout_api, assigned_request.pk)
    staff = User.objects.create_user(
        "+255711000001", full_name="Demo Staff", role=User.Role.STAFF, is_staff=True
    )
    token = staff_token(staff)
    barrier = threading.Barrier(2)
    codes = []

    def approve():
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        barrier.wait()
        try:
            codes.append(client.post(f"{BASE}/visits/{visit.pk}/approve/").status_code)
        finally:
            connection.close()

    threads = [threading.Thread(target=approve) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(codes) == [200, 409]
    assert ScoutPayout.objects.filter(listing_id=visit.listing_id).count() == 1
    assert StaffAction.objects.filter(action="scouting.approve").count() == 1
