"""US2: scout assignments and verified visit submission (contracts/api.md, T024, T025)."""
import pytest
from rest_framework.test import APIClient

from accounts.models import User
from listings.models import Listing, ListingMedia
from scouting import services
from scouting.models import LandlordRequest, ScoutVisit

from tests.conftest import REQUEST_PIN, offset_point, visit_payload

pytestmark = pytest.mark.django_db

ASSIGNMENTS = "/api/v1/scout/assignments/"


def detail_url(pk):
    return f"{ASSIGNMENTS}{pk}/"


def visit_url(pk):
    return f"{ASSIGNMENTS}{pk}/visit/"


def submit(client, request_id, **kwargs):
    return client.post(visit_url(request_id), visit_payload(**kwargs), format="multipart")


# --- Gating -----------------------------------------------------------------------------------


@pytest.mark.parametrize("who", ["tenant", "staff"])
def test_non_scouts_get_403_on_every_scout_route(who, tenant, staff, assigned_request):
    client = APIClient()
    client.force_authenticate(tenant if who == "tenant" else staff)
    for res in (
        client.get(ASSIGNMENTS),
        client.get(detail_url(assigned_request.pk)),
        client.post(visit_url(assigned_request.pk), visit_payload(), format="multipart"),
    ):
        assert res.status_code == 403
        assert res.data["code"] == "not_scout"


def test_anonymous_gets_401(api_client, assigned_request):
    assert api_client.get(ASSIGNMENTS).status_code == 401


# --- Assignments ------------------------------------------------------------------------------


def test_list_shows_only_my_open_assignments_newest_first(
    scout_client, scout, other_scout, make_request, sinza_mori
):
    older = make_request(scout=scout)
    newer = make_request(scout=scout, note="second")
    make_request(scout=other_scout)
    make_request()  # unassigned
    make_request(scout=scout, closed=True)

    res = scout_client.get(ASSIGNMENTS)
    assert res.status_code == 200
    assert [r["id"] for r in res.data["results"]] == [newer.pk, older.pk]
    item = res.data["results"][0]
    assert item["contact_phone"] == "+255754111222"
    assert item["pin_lat"] == pytest.approx(REQUEST_PIN.y)
    assert item["pin_lng"] == pytest.approx(REQUEST_PIN.x)
    assert item["area"] == "Sinza Mori"
    assert item["consent"] is None
    assert item["status"] == "assigned"


def test_assignment_shows_consent_once_recorded(scout_client, assigned_request, sms_consent):
    res = scout_client.get(detail_url(assigned_request.pk))
    assert res.status_code == 200
    assert res.data["consent"]["method"] == "sms"


def test_detail_404_for_other_scouts_and_after_reassignment(
    scout_client, assigned_request, other_scout
):
    other = APIClient()
    other.force_authenticate(other_scout)
    assert other.get(detail_url(assigned_request.pk)).status_code == 404

    assigned_request.assigned_scout = other_scout
    assigned_request.save()
    assert scout_client.get(detail_url(assigned_request.pk)).status_code == 404
    assert other.get(detail_url(assigned_request.pk)).status_code == 200


# --- Submit -----------------------------------------------------------------------------------


def test_submit_creates_private_draft_listing(scout_client, scout, assigned_request, sms_consent, api_client):
    res = submit(scout_client, assigned_request.pk, photos=2)
    assert res.status_code == 201, res.data
    assert res.data["status"] == "submitted"
    assert res.data["location_mismatch"] is False
    assert res.data["distance_m"] <= 5

    visit = ScoutVisit.objects.get(pk=res.data["visit_id"])
    assert visit.scout == scout
    assert visit.capture_accuracy_m == 12
    assert visit.received_at is not None
    assigned_request.refresh_from_db()
    assert assigned_request.status == LandlordRequest.Status.SUBMITTED

    listing = visit.listing
    assert listing.status == Listing.Status.DRAFT
    assert listing.location.equals(assigned_request.pin)
    assert listing.landlord.full_name == "Mama Rehema"
    assert listing.landlord.phone == assigned_request.contact_phone
    assert listing.rent_tsh == 180000
    assert listing.water_source == "shared_tap" and listing.dawasa_water is True
    assert listing.water_tank is True
    assert sorted(listing.amenities) == ["private_toilet", "tiles"]
    media = list(listing.media.all())
    assert [m.kind for m in media] == ["video", "photo", "photo"]
    assert media[0].order == 0 and media[0].thumbnail

    assert api_client.get(f"/api/v1/listings/{listing.pk}/").status_code == 404


def test_accuracy_is_stored_without_limit(scout_client, assigned_request, sms_consent):
    res = submit(scout_client, assigned_request.pk, capture_accuracy_m=850)
    assert res.status_code == 201
    assert ScoutVisit.objects.get().capture_accuracy_m == 850


def test_mismatch_requires_explanation(scout_client, assigned_request, sms_consent):
    far = offset_point(REQUEST_PIN, north_m=400)
    res = submit(scout_client, assigned_request.pk, capture=far)
    assert res.status_code == 400
    assert res.data["code"] == "mismatch_explanation_required"
    assert not ScoutVisit.objects.exists()
    assert not Listing.objects.exists()

    res = submit(scout_client, assigned_request.pk, capture=far, mismatch_explanation="Pin was on the main road")
    assert res.status_code == 201
    assert res.data["location_mismatch"] is True
    assert 380 <= res.data["distance_m"] <= 420
    assert ScoutVisit.objects.get().mismatch_explanation == "Pin was on the main road"


@pytest.mark.parametrize("distance, mismatch", [(150, False), (151, True)])
def test_threshold_is_strictly_greater_than_150(
    monkeypatch, scout_client, assigned_request, sms_consent, distance, mismatch
):
    monkeypatch.setattr(services, "_distance_m", lambda pin, point: distance)
    res = submit(scout_client, assigned_request.pk, mismatch_explanation="x" if mismatch else "")
    assert res.status_code == 201
    assert res.data["location_mismatch"] is mismatch


def test_real_distance_near_threshold(scout_client, assigned_request, sms_consent):
    res = submit(scout_client, assigned_request.pk, capture=offset_point(REQUEST_PIN, north_m=140))
    assert res.status_code == 201
    assert res.data["location_mismatch"] is False
    assert 135 <= res.data["distance_m"] <= 145


def test_video_required(scout_client, assigned_request, sms_consent):
    res = submit(scout_client, assigned_request.pk, videos=0)
    assert res.status_code == 400
    assert res.data["code"] == "video_required"


def test_too_many_videos_or_photos(scout_client, assigned_request, sms_consent):
    assert submit(scout_client, assigned_request.pk, videos=3).status_code == 400
    assert submit(scout_client, assigned_request.pk, photos=11).status_code == 400
    assert not ScoutVisit.objects.exists()


def test_checklist_validation(scout_client, assigned_request, sms_consent):
    for bad in (
        {"rent_tsh": 9_999},
        {"rent_tsh": 10_000_001},
        {"luku_meter": "solar"},
        {"water_source": "well"},
        {"amenities": ["pool"]},
        {"title": "x" * 121},
        {"landlord_name": "x" * 121},
        {"neighborhood": "nowhere"},
    ):
        res = submit(scout_client, assigned_request.pk, **bad)
        assert res.status_code == 400, bad


def test_consent_required(scout_client, assigned_request):
    res = submit(scout_client, assigned_request.pk)
    assert res.status_code == 400
    assert res.data["code"] == "consent_required"


def test_retry_with_same_client_visit_id_is_idempotent(scout_client, assigned_request, sms_consent):
    payload = visit_payload()
    first = scout_client.post(visit_url(assigned_request.pk), payload, format="multipart")
    assert first.status_code == 201
    retry_payload = visit_payload(client_visit_id=payload["client_visit_id"])
    retry = scout_client.post(visit_url(assigned_request.pk), retry_payload, format="multipart")
    assert retry.status_code == 200
    assert retry.data == first.data
    assert ScoutVisit.objects.count() == 1
    assert Listing.objects.count() == 1
    assert ListingMedia.objects.count() == 2


def test_closed_request_is_409(scout_client, assigned_request, sms_consent):
    services.close_as_rejected(assigned_request, "Landlord withdrew")
    # Closed requests are no longer listed, but a queued upload may still arrive.
    res = submit(scout_client, assigned_request.pk)
    assert res.status_code == 409
    assert res.data["code"] == "request_closed"


def test_not_assigned_is_404(scout_client, make_request, other_scout, sms_consent):
    theirs = make_request(scout=other_scout)
    assert submit(scout_client, theirs.pk).status_code == 404
    assert submit(scout_client, 999_999).status_code == 404


def test_resubmission_after_rejection_updates_same_visit(scout_client, assigned_request, sms_consent):
    first = submit(scout_client, assigned_request.pk, photos=2)
    visit = ScoutVisit.objects.get(pk=first.data["visit_id"])
    listing_id = visit.listing_id
    visit.status = ScoutVisit.Status.REJECTED
    visit.rejection_reason = "Video too dark"
    visit.save()
    assigned_request.status = LandlordRequest.Status.REJECTED
    assigned_request.save()

    assert scout_client.get(detail_url(assigned_request.pk)).data["rejection_reason"] == "Video too dark"

    second = submit(scout_client, assigned_request.pk, photos=0, title="Brighter master room")
    assert second.status_code == 201
    assert second.data["visit_id"] == visit.pk
    visit.refresh_from_db()
    assert visit.status == ScoutVisit.Status.SUBMITTED
    assert visit.rejection_reason == ""
    assert visit.listing_id == listing_id
    assert Listing.objects.count() == 1
    assert Listing.objects.get().title == "Brighter master room"
    assert list(ListingMedia.objects.values_list("kind", flat=True)) == ["video"]
    assigned_request.refresh_from_db()
    assert assigned_request.status == LandlordRequest.Status.SUBMITTED


def test_approved_visit_is_409(scout_client, assigned_request, sms_consent):
    first = submit(scout_client, assigned_request.pk)
    ScoutVisit.objects.filter(pk=first.data["visit_id"]).update(status=ScoutVisit.Status.APPROVED)
    res = submit(scout_client, assigned_request.pk)
    assert res.status_code == 409
    assert res.data["code"] == "already_approved"


# --- Role revocation (T025) -------------------------------------------------------------------


def test_role_revocation_returns_open_assignments_to_new(scout, make_request, sinza_mori):
    assigned = make_request(scout=scout)
    visited = make_request(scout=scout, status=LandlordRequest.Status.VISITED)
    submitted = make_request(scout=scout, status=LandlordRequest.Status.SUBMITTED)

    scout.role = User.Role.TENANT
    scout.save()

    for req in (assigned, visited):
        req.refresh_from_db()
        assert req.status == LandlordRequest.Status.NEW
        assert req.assigned_scout is None
        assert req.assigned_at is None
    submitted.refresh_from_db()
    assert submitted.status == LandlordRequest.Status.SUBMITTED
    assert submitted.assigned_scout == scout


def test_saving_a_scout_keeps_assignments(scout, assigned_request):
    scout.full_name = "Asha"
    scout.save()
    assigned_request.refresh_from_db()
    assert assigned_request.assigned_scout == scout
