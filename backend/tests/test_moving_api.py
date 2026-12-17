"""Tenant move endpoints: ownership, shape, flags (US3 scenario 9; contracts/api.md "Moving")."""
import pytest

from accounts.models import User
from tests.conftest import move_payment, pay_move, request_move

pytestmark = pytest.mark.django_db

HIDDEN = (
    "commission", "mover_share", "payout", "wallet", "landlord", "listing", "quoted_by", "provider_ref",
    "request_id",
)


def test_other_users_moves_are_404(api_client, move_request):
    other = User.objects.create_user("+255713000888")
    api_client.force_authenticate(other)
    assert api_client.get(f"/api/v1/me/moves/{move_request.pk}/").status_code == 404
    assert api_client.post(f"/api/v1/me/moves/{move_request.pk}/cancel/").status_code == 404
    assert pay_move(api_client, move_request).status_code == 404
    assert api_client.get("/api/v1/me/moves/").json()["count"] == 0


def test_mover_hidden_until_booked(named_client, quoted_move):
    assert named_client.get(f"/api/v1/me/moves/{quoted_move.pk}/").json()["mover"] is None


@pytest.mark.parametrize("fixture", ["move_request", "quoted_move", "booked_move"])
def test_no_commission_payout_or_landlord_fields(request, named_client, fixture):
    move = request.getfixturevalue(fixture)
    body = named_client.get(f"/api/v1/me/moves/{move.pk}/").json()
    text = str(body).lower()
    for word in HIDDEN:
        assert word not in text, word
    assert set(body) == {
        "id", "size", "move_date", "window", "window_start", "window_end", "pickup", "pickup_note",
        "destination", "destination_note", "helpers", "tenant_note", "status", "price_tsh",
        "quote_expires_at", "mover", "can_pay", "can_cancel", "cancel_reason", "payment", "created_at",
    }


def test_flags(named_client, quoted_move, booked_move):
    body = named_client.get(f"/api/v1/me/moves/{booked_move.pk}/").json()
    assert body["can_pay"] is False and body["can_cancel"] is True
    assert set(body["payment"]) == {"id", "status", "provider", "payer_phone_masked"}


def test_list_is_paginated_newest_first(named_client):
    ids = [request_move(named_client).json()["id"] for _ in range(22)]
    page = named_client.get("/api/v1/me/moves/").json()
    assert page["count"] == 22 and len(page["results"]) == 20
    assert page["results"][0]["id"] == ids[-1]
    assert len(named_client.get("/api/v1/me/moves/?page=2").json()["results"]) == 2


def test_pending_payment_visible_in_detail(named_client, quoted_move):
    pay_move(named_client, quoted_move)
    body = named_client.get(f"/api/v1/me/moves/{quoted_move.pk}/").json()
    assert body["payment"]["id"] == move_payment(quoted_move).pk
    assert body["payment"]["status"] == "pending"
