"""US4: staff approve or reject a submitted visit (T046)."""
import pytest

from listings.models import Listing, ListingMedia
from scouting import services
from scouting.models import LandlordConsent, LandlordRequest, ScoutVisit

from tests.conftest import REQUEST_PIN, make_image, offset_point, visit_payload

pytestmark = pytest.mark.django_db

VISITS = "/admin/scouting/scoutvisit/"
REQUESTS = "/admin/scouting/landlordrequest/"
LISTINGS = "/admin/listings/listing/"


@pytest.fixture
def staff_client(client, staff):
    client.force_login(staff)
    return client


def submit(scout_client, request_id, **kwargs):
    res = scout_client.post(
        f"/api/v1/scout/assignments/{request_id}/visit/", visit_payload(**kwargs), format="multipart"
    )
    assert res.status_code in (200, 201), res.data
    return res


@pytest.fixture
def submitted_visit(scout_client, assigned_request, sms_consent):
    capture = offset_point(REQUEST_PIN, north_m=40)
    submit(scout_client, assigned_request.pk, capture=capture)
    return ScoutVisit.objects.get(request=assigned_request)


def run_action(client, url, action, objs, **extra):
    return client.post(url, {"action": action, "_selected_action": [o.pk for o in objs], **extra}, follow=True)


def messages_of(res):
    return [str(m) for m in res.context["messages"]]


# --- Approve ----------------------------------------------------------------------------------


def test_approve_publishes_with_verification_metadata(staff_client, staff, scout, submitted_visit, api_client):
    res = run_action(staff_client, VISITS, "action_approve", [submitted_visit])
    assert "1 visit(s) approved." in messages_of(res)

    submitted_visit.refresh_from_db()
    listing = Listing.objects.get(pk=submitted_visit.listing_id)
    assert submitted_visit.status == ScoutVisit.Status.APPROVED
    assert submitted_visit.reviewed_by == staff and submitted_visit.reviewed_at is not None
    assert submitted_visit.request.status == LandlordRequest.Status.APPROVED
    assert listing.status == Listing.Status.VERIFIED
    assert listing.verified_by == staff and listing.verified_at is not None
    assert listing.verified_scout == scout
    assert listing.verified_location.equals(submitted_visit.capture_point)
    assert listing.verified_captured_at == submitted_visit.captured_at

    detail = api_client.get(f"/api/v1/listings/{listing.pk}/")
    assert detail.status_code == 200
    for key in ("approx_lat", "approx_lng"):
        assert round(detail.data[key], 3) == detail.data[key]
    body = str(detail.data)
    for secret in ("verified_location", "verified_scout", "landlord", "+255754111222"):
        assert secret not in body
    assert listing.pk in [item["id"] for item in api_client.get("/api/v1/listings/").data["results"]]


def test_approve_refused_without_consent(staff, scout_client, assigned_request, sms_consent):
    submit(scout_client, assigned_request.pk)
    visit = ScoutVisit.objects.get()
    sms_consent.delete()
    with pytest.raises(services.ReviewRefused, match="consent"):
        services.approve_visit(visit, staff)
    assert Listing.objects.get(pk=visit.listing_id).status == Listing.Status.DRAFT


def test_approve_refused_without_video(staff, submitted_visit):
    submitted_visit.listing.media.filter(kind=ListingMedia.Kind.VIDEO).delete()
    with pytest.raises(services.ReviewRefused, match="video"):
        services.approve_visit(submitted_visit, staff)


def test_manual_consent_needs_confirmation(staff_client, staff, scout_client, assigned_request):
    submit(scout_client, assigned_request.pk, consent_slip=make_image("slip.jpg"))
    visit = ScoutVisit.objects.get()
    assert visit.request.consent.method == LandlordConsent.Method.MANUAL

    res = run_action(staff_client, VISITS, "action_approve", [visit])
    assert any("consent slip" in m for m in messages_of(res))
    visit.refresh_from_db()
    assert visit.status == ScoutVisit.Status.SUBMITTED

    run_action(staff_client, VISITS, "action_confirm_consent", [visit])
    consent = LandlordConsent.objects.get(request=assigned_request)
    assert consent.confirmed_by == staff and consent.confirmed_at is not None

    run_action(staff_client, VISITS, "action_approve", [visit])
    visit.refresh_from_db()
    assert visit.status == ScoutVisit.Status.APPROVED


def test_confirm_consent_refused_for_sms(staff, sms_consent):
    with pytest.raises(services.ReviewRefused):
        services.confirm_manual_consent(sms_consent, staff)


def test_approve_refused_for_closed_request(staff, submitted_visit):
    LandlordRequest.objects.filter(pk=submitted_visit.request_id).update(closed=True)
    with pytest.raises(services.ReviewRefused, match="closed"):
        services.approve_visit(submitted_visit, staff)


def test_approved_visit_cannot_be_approved_twice_while_live(staff, submitted_visit):
    services.approve_visit(submitted_visit, staff)
    with pytest.raises(services.ReviewRefused):
        services.approve_visit(submitted_visit, staff)


def test_reapproval_after_unpublish(staff, submitted_visit, api_client):
    services.approve_visit(submitted_visit, staff)
    listing = Listing.objects.get(pk=submitted_visit.listing_id)
    listing.unpublish()
    assert api_client.get(f"/api/v1/listings/{listing.pk}/").status_code == 404

    services.approve_visit(submitted_visit, staff)
    listing.refresh_from_db()
    assert listing.status == Listing.Status.VERIFIED
    assert api_client.get(f"/api/v1/listings/{listing.pk}/").status_code == 200


def test_reapproval_reruns_checks(staff, submitted_visit):
    services.approve_visit(submitted_visit, staff)
    listing = Listing.objects.get(pk=submitted_visit.listing_id)
    listing.unpublish()
    LandlordConsent.objects.filter(request_id=submitted_visit.request_id).delete()
    with pytest.raises(services.ReviewRefused, match="consent"):
        services.approve_visit(submitted_visit, staff)


# --- Reject -----------------------------------------------------------------------------------


def test_reject_asks_for_reason_then_hides_listing(
    staff_client, staff, scout_client, submitted_visit, api_client
):
    res = staff_client.post(VISITS, {"action": "action_reject", "_selected_action": [submitted_visit.pk]})
    assert res.status_code == 200
    assert b"reason" in res.content
    submitted_visit.refresh_from_db()
    assert submitted_visit.status == ScoutVisit.Status.SUBMITTED

    run_action(staff_client, VISITS, "action_reject", [submitted_visit], apply="1", reason="Video too dark")
    submitted_visit.refresh_from_db()
    assert submitted_visit.status == ScoutVisit.Status.REJECTED
    assert submitted_visit.rejection_reason == "Video too dark"
    assert submitted_visit.reviewed_by == staff
    assert submitted_visit.request.status == LandlordRequest.Status.REJECTED
    assert api_client.get(f"/api/v1/listings/{submitted_visit.listing_id}/").status_code == 404

    detail = scout_client.get(f"/api/v1/scout/assignments/{submitted_visit.request_id}/")
    assert detail.data["rejection_reason"] == "Video too dark"
    assert detail.data["status"] == "rejected"


def test_reject_requires_reason(staff, submitted_visit):
    with pytest.raises(services.ReviewRefused):
        services.reject_visit(submitted_visit, staff, "   ")


def test_resubmission_after_reject_is_submitted(staff, scout_client, submitted_visit):
    services.reject_visit(submitted_visit, staff, "Blurry")
    submit(scout_client, submitted_visit.request_id)
    submitted_visit.refresh_from_db()
    assert submitted_visit.status == ScoutVisit.Status.SUBMITTED
    assert submitted_visit.rejection_reason == ""
    assert submitted_visit.request.status == LandlordRequest.Status.SUBMITTED


def test_approved_visit_cannot_be_rejected(staff, submitted_visit):
    services.approve_visit(submitted_visit, staff)
    with pytest.raises(services.ReviewRefused):
        services.reject_visit(submitted_visit, staff, "Too late")


# --- Admin gating and pages -------------------------------------------------------------------


def test_non_staff_cannot_reach_visit_admin(client, tenant, submitted_visit):
    client.force_login(tenant)
    res = client.post(VISITS, {"action": "action_approve", "_selected_action": [submitted_visit.pk]})
    assert res.status_code == 302 and "/admin/login/" in res["Location"]
    submitted_visit.refresh_from_db()
    assert submitted_visit.status == ScoutVisit.Status.SUBMITTED


def test_visit_admin_pages_render(staff_client, scout_client, assigned_request):
    submit(scout_client, assigned_request.pk, consent_slip=make_image("slip.jpg"))
    visit = ScoutVisit.objects.get()
    assert staff_client.get(VISITS).status_code == 200
    res = staff_client.get(f"{VISITS}{visit.pk}/change/")
    assert res.status_code == 200
    assert b"View slip" in res.content
    assert b"Capture point" in res.content
    assert staff_client.get(f"{VISITS}add/").status_code == 403


def test_listing_admin_mark_verified_refuses_scouted_listing(staff_client, submitted_visit):
    res = run_action(staff_client, LISTINGS, "action_mark_verified", [submitted_visit.listing])
    assert any("scout visit" in m for m in messages_of(res))
    assert Listing.objects.get(pk=submitted_visit.listing_id).status == Listing.Status.DRAFT


# --- Closing a request (T049) -----------------------------------------------------------------


def test_close_keeps_draft_and_blocks_submissions(staff_client, scout_client, submitted_visit):
    run_action(
        staff_client, REQUESTS, "action_close_rejected", [submitted_visit.request],
        apply="1", reason="Landlord withdrew",
    )
    req = LandlordRequest.objects.get(pk=submitted_visit.request_id)
    assert req.closed and req.status == LandlordRequest.Status.REJECTED
    assert Listing.objects.get(pk=submitted_visit.listing_id).status == Listing.Status.DRAFT

    res = scout_client.post(
        f"/api/v1/scout/assignments/{req.pk}/visit/", visit_payload(), format="multipart"
    )
    assert res.status_code == 409 and res.data["code"] == "request_closed"


def test_approved_request_cannot_be_closed(staff_client, staff, submitted_visit):
    services.approve_visit(submitted_visit, staff)
    res = run_action(
        staff_client, REQUESTS, "action_close_rejected", [submitted_visit.request],
        apply="1", reason="Oops",
    )
    assert any("skipped" in m for m in messages_of(res))
    req = LandlordRequest.objects.get(pk=submitted_visit.request_id)
    assert not req.closed and req.status == LandlordRequest.Status.APPROVED
