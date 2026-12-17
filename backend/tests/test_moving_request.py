"""Asking for a moving truck (US3 scenarios 1–2; research R6)."""
import pytest

from accounts.models import User
from moving.models import MoveRequest, MovingSettings
from tests.conftest import DESTINATION, PICKUP, request_move

pytestmark = pytest.mark.django_db


def test_request_is_created_waiting_for_quote(named_client, named_tenant):
    res = request_move(named_client)
    assert res.status_code == 201, res.json()
    body = res.json()
    assert body["status"] == "requested" and body["price_tsh"] is None and body["mover"] is None
    assert body["pickup"] == PICKUP and body["destination"] == DESTINATION
    assert body["window_start"].endswith("T08:00:00+03:00") and body["window_end"].endswith("T11:00:00+03:00")
    assert body["can_pay"] is False and body["can_cancel"] is False and body["payment"] is None
    assert MoveRequest.objects.get().user == named_tenant


@pytest.mark.parametrize("days", [0, -1, 31])
def test_date_must_be_tomorrow_up_to_max_days_ahead(named_client, days):
    res = request_move(named_client, days_ahead=days)
    assert res.status_code == 400 and res.json()["code"] == "invalid_date"
    assert not MoveRequest.objects.exists()


def test_date_limits_follow_settings(named_client):
    assert request_move(named_client, days_ahead=1).status_code == 201
    assert request_move(named_client, days_ahead=30).status_code == 201
    cfg = MovingSettings.current()
    cfg.max_days_ahead = 10
    cfg.save()
    assert request_move(named_client, days_ahead=11).json()["code"] == "invalid_date"


@pytest.mark.parametrize("field,value,code", [
    ("size", "lorry", "invalid_size"),
    ("window", "night", "invalid_window"),
    ("helpers", 5, "invalid_helpers"),
    ("helpers", -1, "invalid_helpers"),
    ("pickup", {"lat": 200, "lng": 39}, "invalid_point"),
    ("destination", {"lat": "x"}, "invalid_point"),
])
def test_field_validation(named_client, field, value, code):
    res = request_move(named_client, **{field: value})
    assert res.status_code == 400 and res.json()["code"] == code


def test_helpers_zero_to_max_allowed(named_client):
    assert request_move(named_client, helpers=0).status_code == 201
    assert request_move(named_client, helpers=4).status_code == 201


def test_needs_login(api_client):
    assert request_move(api_client).status_code == 401
    assert api_client.get("/api/v1/me/moves/defaults/").status_code == 401


def test_defaults_without_a_deal(named_client):
    body = named_client.get("/api/v1/me/moves/defaults/").json()
    assert body["destination"] is None
    assert body["sizes"] == ["kirikuu", "canter"]
    assert [w["key"] for w in body["windows"]] == ["morning", "midday", "afternoon"]
    assert body["windows"][0] == {"key": "morning", "start": "08:00", "end": "11:00"}
    assert body["max_days_ahead"] == 30 and body["max_helpers"] == 4


def test_defaults_use_newest_closed_deal_home_only(named_client, closed_deal):
    body = named_client.get("/api/v1/me/moves/defaults/").json()
    point = closed_deal.listing.location
    assert body["destination"] == {"lat": round(point.y, 6), "lng": round(point.x, 6)}
    # Only the point: no listing, landlord or deal data anywhere in the response.
    text = str(body)
    for leaked in ("listing", "landlord", closed_deal.reference, closed_deal.listing.landlord.phone):
        assert leaked not in text


def test_defaults_ignore_other_tenants_deals(api_client, closed_deal):
    other = User.objects.create_user("+255713000999")
    api_client.force_authenticate(other)
    assert api_client.get("/api/v1/me/moves/defaults/").json()["destination"] is None


def test_defaults_ignore_deals_that_are_not_closed(named_client, paid_deal):
    assert named_client.get("/api/v1/me/moves/defaults/").json()["destination"] is None
