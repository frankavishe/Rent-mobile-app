"""US1: landlord "Nina Chumba / Nyumba" requests (contracts/api.md)."""
from datetime import timedelta

import pytest
from django.contrib.gis.geos import Point
from django.utils import timezone

from accounts.models import User
from scouting.models import LandlordRequest

from tests.conftest import REQUEST_PIN

pytestmark = pytest.mark.django_db

URL = "/api/v1/landlord-requests/"
MINE = "/api/v1/me/landlord-requests/"
BODY = {"lat": -6.7766, "lng": 39.2250, "listing_type": "master", "note": "Near Shekilango Rd"}


def test_anonymous_is_rejected(api_client):
    assert api_client.post(URL, BODY, format="json").status_code == 401
    assert api_client.get(MINE).status_code == 401


def test_create_defaults_contact_phone_to_user(tenant_client, tenant):
    res = tenant_client.post(URL, BODY, format="json")
    assert res.status_code == 201
    assert res.data["contact_phone"] == tenant.phone
    assert res.data["status"] == "new"
    assert res.data["listing_type"] == "master"
    req = LandlordRequest.objects.get(pk=res.data["id"])
    assert req.requester == tenant
    assert req.pin.x == pytest.approx(39.2250) and req.pin.y == pytest.approx(-6.7766)


def test_create_minimal_body(tenant_client):
    res = tenant_client.post(URL, {"lat": -6.7766, "lng": 39.2250}, format="json")
    assert res.status_code == 201
    assert res.data["listing_type"] == "" and res.data["note"] == ""


def test_contact_phone_is_normalized(tenant_client):
    res = tenant_client.post(URL, {**BODY, "contact_phone": "0712 345 679"}, format="json")
    assert res.status_code == 201
    assert res.data["contact_phone"] == "+255712345679"


def test_invalid_phone(tenant_client):
    res = tenant_client.post(URL, {**BODY, "contact_phone": "12345"}, format="json")
    assert res.status_code == 400
    assert res.data["code"] == "invalid_phone"


@pytest.mark.parametrize("patch", [
    {"note": "x" * 301},
    {"lat": 120},
    {"lng": "east"},
    {"listing_type": "castle"},
])
def test_field_errors(tenant_client, patch):
    assert tenant_client.post(URL, {**BODY, **patch}, format="json").status_code == 400


def test_missing_pin(tenant_client):
    res = tenant_client.post(URL, {"note": "hi"}, format="json")
    assert res.status_code == 400
    assert "lat" in res.data and "lng" in res.data


def test_rate_limit(tenant_client, settings):
    settings.LANDLORD_REQUESTS_PER_DAY = 5
    far = [(-6.70 - i * 0.01, 39.20) for i in range(6)]
    for lat, lng in far[:5]:
        assert tenant_client.post(URL, {"lat": lat, "lng": lng}, format="json").status_code == 201
    res = tenant_client.post(URL, {"lat": far[5][0], "lng": far[5][1]}, format="json")
    assert res.status_code == 429
    assert res.data["code"] == "request_rate_limited"


def test_rate_limit_window_is_24_hours(tenant_client, tenant, make_request, settings):
    settings.LANDLORD_REQUESTS_PER_DAY = 1
    old = make_request(requester=tenant)
    LandlordRequest.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(hours=25))
    assert tenant_client.post(URL, BODY, format="json").status_code == 201


def test_rate_limit_is_per_user(tenant_client, make_request, settings):
    settings.LANDLORD_REQUESTS_PER_DAY = 1
    other = User.objects.create_user("+255713000000")
    make_request(requester=other, pin=Point(39.30, -6.80))
    assert tenant_client.post(URL, BODY, format="json").status_code == 201


def _post_dup(client):
    res = client.post(URL, BODY, format="json")
    assert res.status_code == 201
    return LandlordRequest.objects.get(pk=res.data["id"]).possible_duplicate


def test_possible_duplicate_within_50m(tenant_client, make_request):
    other = User.objects.create_user("+255713000001")
    # ~30 m north of BODY's pin.
    make_request(requester=other, pin=Point(39.2250, -6.77633))
    assert _post_dup(tenant_client) is True


def test_not_duplicate_when_far(tenant_client, make_request):
    make_request(pin=Point(39.2260, -6.7766))  # ~110 m east
    assert _post_dup(tenant_client) is False


def test_not_duplicate_when_closed(tenant_client, make_request):
    make_request(pin=REQUEST_PIN, closed=True)
    assert _post_dup(tenant_client) is False


def test_not_duplicate_when_older_than_30_days(tenant_client, make_request):
    old = make_request(pin=REQUEST_PIN)
    LandlordRequest.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=31))
    assert _post_dup(tenant_client) is False


def test_my_requests_only_mine(tenant_client, tenant, make_request, scout):
    other = User.objects.create_user("+255713000002")
    mine = make_request(requester=tenant, scout=scout, rejection_reason="")
    make_request(requester=other)
    res = tenant_client.get(MINE)
    assert res.status_code == 200
    assert res.data["count"] == 1
    item = res.data["results"][0]
    assert item["id"] == mine.id
    assert item["status"] == "assigned"
    assert set(item) == {
        "id", "status", "listing_type", "note", "contact_phone", "lat", "lng",
        "created_at", "rejection_reason",
    }
    assert scout.phone not in str(res.data)


def test_my_requests_paginated_newest_first(tenant_client, tenant, make_request):
    created = [make_request(requester=tenant) for _ in range(22)]
    res = tenant_client.get(MINE)
    assert res.data["count"] == 22
    assert len(res.data["results"]) == 20
    assert res.data["next"] is not None
    assert res.data["results"][0]["id"] == created[-1].id


# --- Staff admin (T018) ---

REQ_CHANGELIST = "/admin/scouting/landlordrequest/"


@pytest.fixture
def staff_client(client, staff):
    client.force_login(staff)
    return client


def test_admin_changelist_and_change_page(staff_client, make_request):
    req = make_request(possible_duplicate=True)
    assert staff_client.get(REQ_CHANGELIST).status_code == 200
    assert staff_client.get(f"{REQ_CHANGELIST}{req.pk}/change/").status_code == 200


def test_admin_assigning_scout_sets_status(rf, staff, make_request, scout):
    from django.contrib.admin.sites import site

    req = make_request()
    model_admin = site._registry[LandlordRequest]
    req.assigned_scout = scout

    class Form:
        changed_data = ["assigned_scout"]

    request = rf.post("/")
    request.user = staff
    model_admin.save_model(request, req, Form(), change=True)
    req.refresh_from_db()
    assert req.status == LandlordRequest.Status.ASSIGNED
    assert req.assigned_at is not None


def test_admin_scout_choices_limited_to_scouts(rf, staff, scout, tenant):
    from django.contrib.admin.sites import site

    request = rf.get("/")
    request.user = staff
    form_class = site._registry[LandlordRequest].get_form(request)
    choices = form_class().fields["assigned_scout"].queryset
    assert scout in choices and tenant not in choices and staff not in choices


def test_admin_close_as_rejected_asks_for_reason(staff_client, make_request):
    req = make_request()
    form = {"action": "action_close_rejected", "_selected_action": [req.pk]}
    res = staff_client.post(REQ_CHANGELIST, form)
    assert res.status_code == 200 and b"reason" in res.content
    req.refresh_from_db()
    assert not req.closed

    staff_client.post(REQ_CHANGELIST, {**form, "apply": "1", "reason": "Landlord withdrew"})
    req.refresh_from_db()
    assert req.closed
    assert req.status == LandlordRequest.Status.REJECTED
    assert req.rejection_reason == "Landlord withdrew"


def test_admin_assign_goes_through_assign_scout(staff_client, make_request, scout):
    """T069: the admin change form assigns through `services.assign_scout`."""
    req = make_request()
    url = f"{REQ_CHANGELIST}{req.pk}/change/"
    form = {
        "contact_phone": req.contact_phone, "listing_type": req.listing_type, "note": "",
        "pin": req.pin.geojson, "assigned_scout": scout.pk,
    }
    res = staff_client.post(url, form, follow=True)
    assert res.status_code == 200
    req.refresh_from_db()
    assert req.assigned_scout == scout
    assert req.status == LandlordRequest.Status.ASSIGNED
    assert req.assigned_at is not None


def test_admin_assign_on_a_closed_request_is_refused(staff_client, make_request, scout):
    req = make_request(closed=True, status=LandlordRequest.Status.REJECTED)
    url = f"{REQ_CHANGELIST}{req.pk}/change/"
    form = {
        "contact_phone": req.contact_phone, "listing_type": req.listing_type, "note": "",
        "pin": req.pin.geojson, "assigned_scout": scout.pk,
    }
    res = staff_client.post(url, form, follow=True)
    assert any("Scout not assigned" in str(m) for m in res.context["messages"])
    req.refresh_from_db()
    assert req.assigned_scout is None and req.status == LandlordRequest.Status.REJECTED
