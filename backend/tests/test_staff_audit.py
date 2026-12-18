"""Audit trail (T023, research R5)."""

import pytest
from django.db import transaction
from rest_framework.test import APIRequestFactory

from listings.models import Landlord
from staff import audit
from staff.models import StaffAction

pytestmark = pytest.mark.django_db


@pytest.fixture
def request_as(staff_user):
    request = APIRequestFactory().post("/")
    request.user = staff_user
    return request


def test_record_inside_a_failed_transaction_leaves_no_row(request_as, landlord):
    with pytest.raises(RuntimeError):
        with transaction.atomic():
            audit.record(request_as, "listings.landlord_update", landlord)
            raise RuntimeError("the action failed")
    assert StaffAction.objects.count() == 0


def test_actions_are_append_only(request_as, landlord):
    entry = audit.record(request_as, "listings.landlord_update", landlord, reason="why")
    entry.reason = "changed"
    with pytest.raises(RuntimeError):
        entry.save()
    with pytest.raises(RuntimeError):
        entry.delete()
    assert StaffAction.objects.get().reason == "why"


def test_phone_and_nida_changes_are_masked_and_repr_has_no_phone(request_as, landlord):
    entry = audit.record(
        request_as, "listings.landlord_update", landlord,
        changes={"phone": ["+255754111222", "+255754999888"], "nida": ["1", "2"],
                 "full_name": ["A", "B"]},
    )
    assert entry.changes == {"phone": "changed", "nida": "changed", "full_name": ["A", "B"]}
    assert "754111222" not in entry.object_repr
    assert entry.object_type == "listings.landlord"
    assert entry.object_id == str(landlord.pk)


def test_diff_returns_only_changed_fields(landlord):
    before = audit.snapshot(landlord, ["full_name", "channel", "notes"])
    landlord.full_name = "Mama Neema"
    after = audit.snapshot(landlord, ["full_name", "channel", "notes"])
    assert audit.diff(before, after) == {"full_name": ["Mzee Juma Bakari", "Mama Neema"]}


def test_audit_list_filters_by_object(staff_client, staff_user, request_as, landlord):
    other = Landlord.objects.create(full_name="Other", phone="+255754000111")
    audit.record(request_as, "listings.landlord_update", landlord)
    audit.record(request_as, "listings.landlord_update", other)
    response = staff_client.get(
        "/api/v1/staff/audit/", {"object_type": "listings.landlord", "object_id": landlord.pk}
    )
    assert response.status_code == 200
    assert response.data["count"] == 1
    row = response.data["results"][0]
    assert row["actor"] == {"id": staff_user.pk, "full_name": "Demo Staff"}
    assert row["action"] == "listings.landlord_update"
