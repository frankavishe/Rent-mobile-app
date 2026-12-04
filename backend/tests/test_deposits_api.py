"""US3: the tenant's deposit history (contracts/api.md)."""
from datetime import timedelta

import pytest
from rest_framework.test import APIClient

from accounts.models import User
from deposits.models import Deposit, RentCredit
from tests.conftest import book_and_pay, book_viewing, local_at
from viewings import services

pytestmark = pytest.mark.django_db

URL = "/api/v1/me/deposits/"


@pytest.fixture
def staff(db):
    return User.objects.create_superuser("+255700000001")


def test_requires_login(api_client):
    assert api_client.get(URL).status_code == 401


def test_lists_own_deposits_newest_first(named_client, bookable_listing, make_listing, make_window):
    from datetime import time

    first = book_and_pay(named_client, bookable_listing, local_at(1, 10)).json()
    other = make_listing(title="Studio")
    for weekday in range(7):
        make_window(other, weekday, time(8), time(20))
    second = book_viewing(named_client, other, local_at(2, 10)).json()
    body = named_client.get(URL).json()
    assert body["count"] == 2 and body["credit_total_tsh"] == 0
    assert [d["viewing"]["id"] for d in body["results"]] == [second["id"], first["id"]]
    item = body["results"][1]
    assert item == {
        "id": item["id"], "status": "held", "amount_tsh": 5000, "provider": "mpesa",
        "payer_phone_masked": "•••• 456", "created_at": item["created_at"], "settled_at": None,
        "viewing": {"id": first["id"], "starts_at": item["viewing"]["starts_at"], "status": "confirmed"},
        "listing": {"id": bookable_listing.pk, "title": "Master room near Shekilango",
                    "neighborhood": item["listing"]["neighborhood"]},
    }


def test_other_tenants_deposits_are_hidden(named_client, paid_booking):
    stranger = APIClient()
    stranger.force_authenticate(User.objects.create_user("+255713000009", full_name="X"))
    assert stranger.get(URL).json()["count"] == 0
    assert stranger.get(f"{URL}{paid_booking.deposit.pk}/").status_code == 404
    assert named_client.get(f"{URL}{paid_booking.deposit.pk}/").status_code == 200


def test_credit_total_excludes_voided(named_client, paid_booking, staff):
    services.mark_attended(
        paid_booking, staff, now=paid_booking.starts_at + timedelta(minutes=5), taking_room=True
    )
    assert named_client.get(URL).json()["credit_total_tsh"] == 5000
    RentCredit.objects.update(voided_at=paid_booking.starts_at)
    assert named_client.get(URL).json()["credit_total_tsh"] == 0
    assert named_client.get(URL).json()["results"][0]["status"] == "credited"


def test_paginated(named_client, paid_booking):
    body = named_client.get(URL).json()
    assert {"count", "next", "previous", "results", "credit_total_tsh"} <= set(body)


def test_refund_pending_and_failed_read_in_progress(named_client, paid_booking):
    Deposit.objects.update(status="refund_failed")
    assert named_client.get(URL).json()["results"][0]["status"] == "refund_in_progress"
