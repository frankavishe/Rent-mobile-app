"""Staff listings, landlords, media, windows and listing actions (T047)."""

from datetime import time

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from deals.models import LandlordPayoutAccount
from listings.models import Landlord, Listing, ListingMedia
from signs.models import GateSign
from staff.models import StaffAction
from tests.conftest import make_image, make_video, staff_post
from viewings.models import BlockedDate, VisitingWindow

pytestmark = pytest.mark.django_db

BASE = "/api/v1/staff/"


def listing_body(neighbourhood, landlord, **overrides):
    body = {
        "title": "Self-contained near Mori",
        "description": "Bright room",
        "listing_type": "self_contained",
        "rent_tsh": 250_000,
        "advance_months": 6,
        "neighbourhood": neighbourhood.pk,
        "landlord": landlord.pk,
        "location": {"lat": -6.776543, "lng": 39.224987},
        "landmark": "Near Mori bus stop",
        "amenities": ["tiles"],
    }
    body.update(overrides)
    return body


# --- Neighbourhoods and landlords ------------------------------------------------------------


def test_neighbourhood_crud(staff_client):
    body = {"name": "Sinza Kijiweni", "slug": "sinza-kijiweni", "ward": "Sinza",
            "district": "Ubungo", "center": {"lat": -6.78, "lng": 39.22}}
    response, action = staff_post(staff_client, "listings/neighbourhoods/", body)
    assert response.status_code == 201, response.data
    assert action.action == "listings.neighbourhood_create"
    assert response["X-Staff-Action"] == str(action.pk)
    pk = response.data["id"]
    patch = staff_client.patch(f"{BASE}listings/neighbourhoods/{pk}/", {"ward": "Sinza B"}, format="json")
    assert patch.status_code == 200
    assert StaffAction.objects.filter(action="listings.neighbourhood_update").get().changes == {
        "ward": ["Sinza", "Sinza B"]
    }


def test_landlord_create_normalizes_phones_and_audits_without_phone(staff_client):
    body = {"full_name": "Mama Neema", "phone": "0754 222 333", "caretaker_phone": "0713000444",
            "channel": "whatsapp", "language": "en"}
    response, action = staff_post(staff_client, "listings/landlords/", body)
    assert response.status_code == 201, response.data
    landlord = Landlord.objects.get(pk=response.data["id"])
    assert landlord.phone == "+255754222333"
    assert landlord.caretaker_phone == "+255713000444"
    assert action.changes["phone"] == "changed"
    assert "754222333" not in action.object_repr


def test_landlord_invalid_phone(staff_client):
    response = staff_client.post(f"{BASE}listings/landlords/", {"full_name": "X", "phone": "12"}, format="json")
    assert response.status_code == 400
    assert response.data["code"] == "invalid_phone"
    assert "phone" in response.data["field_errors"]


def test_landlord_search_and_payout_account(staff_client, landlord):
    found = staff_client.get(f"{BASE}listings/landlords/", {"search": "Juma"}).data
    assert found["count"] == 1
    url = f"{BASE}listings/landlords/{landlord.pk}/payout-account/"
    bad = staff_client.put(url, {"kind": "wallet", "wallet_provider": "mpesa", "wallet_phone": "1"}, format="json")
    assert bad.status_code == 400
    assert "wallet_phone" in bad.data["field_errors"]
    ok = staff_client.put(url, {"kind": "wallet", "wallet_provider": "mpesa", "wallet_phone": "0754111222"}, format="json")
    assert ok.status_code == 200, ok.data
    assert ok.data["payout_account"]["kind"] == "wallet"
    account = LandlordPayoutAccount.objects.get(landlord=landlord)
    assert account.wallet_phone == "+255754111222"
    bank = staff_client.put(url, {"kind": "bank", "bank_name": "CRDB", "account_name": "Juma",
                                  "account_number": "0150123456789"}, format="json")
    assert bank.status_code == 200
    account.refresh_from_db()
    assert account.kind == "bank" and account.wallet_phone == ""
    assert StaffAction.objects.filter(action="listings.payout_account").count() == 2


# --- Listing CRUD ----------------------------------------------------------------------------


def test_create_listing_is_a_draft_with_exact_location(staff_client, sinza_mori, landlord):
    response, action = staff_post(staff_client, "listings/", listing_body(sinza_mori, landlord))
    assert response.status_code == 201, response.data
    assert response.data["status"] == "draft"
    assert response.data["location"] == {"lat": -6.776543, "lng": 39.224987}
    assert response.data["landlord"]["full_name"] == "Mzee Juma Bakari"
    assert action.action == "listings.create"
    assert action.changes["rent_tsh"] == [None, 250000]


@pytest.mark.parametrize("location", [{"lat": 95, "lng": 39}, {"lat": -6.7}, "x"])
def test_invalid_location(staff_client, sinza_mori, landlord, location):
    response = staff_client.post(f"{BASE}listings/", listing_body(sinza_mori, landlord, location=location), format="json")
    assert response.status_code == 400
    assert response.data["code"] == "invalid_location"


def test_rent_must_be_in_range(staff_client, sinza_mori, landlord):
    response = staff_client.post(f"{BASE}listings/", listing_body(sinza_mori, landlord, rent_tsh=500), format="json")
    assert response.status_code == 400
    assert "rent_tsh" in response.data["field_errors"]


def test_list_filters_and_patch(staff_client, make_listing, sinza_mori, landlord):
    draft = make_listing(status=Listing.Status.DRAFT, title="Draft room")
    make_listing(with_media=False, status=Listing.Status.DRAFT, title="Bare room")
    make_listing(title="Live room")
    data = staff_client.get(f"{BASE}listings/", {"status": "draft"}).data
    assert data["count"] == 2
    assert staff_client.get(f"{BASE}listings/", {"has_media": "false"}).data["count"] == 1
    assert staff_client.get(f"{BASE}listings/", {"source": "staff"}).data["count"] == 3
    assert staff_client.get(f"{BASE}listings/", {"search": "Live"}).data["count"] == 1
    row = data["results"][0]
    assert {"media_count", "not_as_advertised_count", "source"} <= set(row)

    response = staff_client.patch(f"{BASE}listings/{draft.pk}/", {"rent_tsh": 175_000}, format="json")
    assert response.status_code == 200, response.data
    assert StaffAction.objects.get(action="listings.update").changes == {"rent_tsh": [150000, 175000]}


# --- Media -----------------------------------------------------------------------------------


def test_photo_upload_gets_a_thumbnail(staff_client, make_listing):
    listing = make_listing(status=Listing.Status.DRAFT, with_media=False)
    response = staff_client.post(
        f"{BASE}listings/{listing.pk}/media/", {"kind": "photo", "file": make_image()}, format="multipart"
    )
    assert response.status_code == 201, response.data
    assert response.data["thumbnail_url"]
    assert StaffAction.objects.get().action == "listings.media_add"


def test_video_needs_a_poster(staff_client, make_listing):
    listing = make_listing(status=Listing.Status.DRAFT, with_media=False)
    url = f"{BASE}listings/{listing.pk}/media/"
    refused = staff_client.post(url, {"kind": "video", "file": make_video()}, format="multipart")
    assert refused.status_code == 400
    assert "thumbnail" in refused.data["field_errors"]
    ok = staff_client.post(
        url, {"kind": "video", "file": make_video(), "thumbnail": make_image("poster.jpg")}, format="multipart"
    )
    assert ok.status_code == 201, ok.data


def test_oversize_and_wrong_type_refused(staff_client, make_listing):
    listing = make_listing(status=Listing.Status.DRAFT, with_media=False)
    url = f"{BASE}listings/{listing.pk}/media/"
    big = SimpleUploadedFile("big.jpg", b"\xff" * (10 * 1024 * 1024 + 1), content_type="image/jpeg")
    assert staff_client.post(url, {"kind": "photo", "file": big}, format="multipart").status_code == 400
    gif = SimpleUploadedFile("a.gif", b"GIF89a", content_type="image/gif")
    assert staff_client.post(url, {"kind": "photo", "file": gif}, format="multipart").status_code == 400
    assert not ListingMedia.objects.filter(listing=listing).exists()


def test_reorder_and_delete_media(staff_client, make_listing):
    listing = make_listing(status=Listing.Status.DRAFT)
    media = listing.media.get()
    url = f"{BASE}listings/{listing.pk}/media/{media.pk}/"
    assert staff_client.patch(url, {"order": 3}, format="json").status_code == 200
    media.refresh_from_db()
    assert media.order == 3
    assert staff_client.delete(url).status_code == 204
    assert not listing.media.exists()


def test_last_media_of_a_verified_listing_cannot_be_deleted(staff_client, make_listing):
    listing = make_listing()
    media = listing.media.get()
    response = staff_client.delete(f"{BASE}listings/{listing.pk}/media/{media.pk}/")
    assert response.status_code == 400
    assert response.data["code"] == "no_media"


# --- Windows and blocked dates ---------------------------------------------------------------


def test_overlapping_windows_refused_and_nothing_replaced(staff_client, make_listing, make_window):
    listing = make_listing()
    make_window(listing, 2)
    url = f"{BASE}listings/{listing.pk}/windows/"
    bad = staff_client.put(url, {"windows": [
        {"weekday": 0, "start_time": "09:00", "end_time": "12:00"},
        {"weekday": 0, "start_time": "11:00", "end_time": "13:00"},
    ]}, format="json")
    assert bad.status_code == 400
    assert "overlap" in bad.data["detail"]
    assert list(VisitingWindow.objects.filter(listing=listing).values_list("weekday", flat=True)) == [2]

    ok = staff_client.put(url, {"windows": [
        {"weekday": 0, "start_time": "09:00", "end_time": "12:00"},
        {"weekday": 0, "start_time": "15:00", "end_time": "18:00"},
    ]}, format="json")
    assert ok.status_code == 200, ok.data
    assert len(ok.data["windows"]) == 2
    assert VisitingWindow.objects.filter(listing=listing).count() == 2
    assert StaffAction.objects.get(action="listings.windows")


def test_admin_formset_shares_the_overlap_rule():
    from viewings.services import validate_windows
    from django.core.exceptions import ValidationError

    with pytest.raises(ValidationError):
        validate_windows([(0, time(9), time(12)), (0, time(11), time(13))])
    validate_windows([(0, time(9), time(12)), (1, time(11), time(13))])


def test_blocked_dates_warn_about_upcoming_bookings(staff_client, paid_booking):
    listing = paid_booking.listing
    day = timezone.localdate(paid_booking.starts_at)
    response = staff_client.put(
        f"{BASE}listings/{listing.pk}/blocked-dates/",
        {"dates": [{"date": str(day), "note": "Funeral"}, {"date": str(day)}]}, format="json",
    )
    assert response.status_code == 200, response.data
    assert BlockedDate.objects.filter(listing=listing).count() == 1
    assert len(response.data["warnings"]) == 1
    assert f"#{paid_booking.pk}" in response.data["warnings"][0]


# --- Actions ---------------------------------------------------------------------------------


def test_mark_verified_publishes_to_tenants(staff_client, staff_user, make_listing, api_client):
    listing = make_listing(status=Listing.Status.DRAFT)
    response, action = staff_post(staff_client, f"listings/{listing.pk}/mark-verified/")
    assert response.status_code == 200, response.data
    assert response.data["status"] == "verified"
    assert response.data["verified_by"]["id"] == staff_user.pk
    assert action.action == "listings.mark_verified"
    assert action.changes == {"status": ["draft", "verified"]}
    ids = [row["id"] for row in api_client.get("/api/v1/listings/").data["results"]]
    assert listing.pk in ids


def test_mark_verified_without_media(staff_client, make_listing):
    listing = make_listing(status=Listing.Status.DRAFT, with_media=False)
    response, action = staff_post(staff_client, f"listings/{listing.pk}/mark-verified/")
    assert response.status_code == 400
    assert response.data["code"] == "no_media"
    assert action is None


def test_mark_verified_refused_for_scout_listing(staff_client, make_listing, assigned_request, scout):
    from scouting.models import ScoutVisit

    listing = make_listing(status=Listing.Status.DRAFT)
    ScoutVisit.objects.create(
        request=assigned_request, scout=scout, listing=listing,
        capture_point=listing.location, capture_accuracy_m=5, captured_at=timezone.now(),
        received_at=timezone.now(), distance_m=10,
    )
    response = staff_client.post(f"{BASE}listings/{listing.pk}/mark-verified/")
    assert response.status_code == 409
    assert response.data["code"] == "scout_listing"
    detail = staff_client.get(f"{BASE}listings/{listing.pk}/").data
    assert detail["source"] == "scout"
    assert "mark_verified" not in detail["allowed_actions"]


def test_mark_rented_and_unpublish_warn(staff_client, paid_booking):
    listing = paid_booking.listing
    rented = staff_client.post(f"{BASE}listings/{listing.pk}/mark-rented/")
    assert rented.status_code == 200
    assert rented.data["status"] == "rented"
    assert len(rented.data["warnings"]) == 1
    again = staff_client.post(f"{BASE}listings/{listing.pk}/mark-rented/")
    assert again.status_code == 409
    assert again.data["status"] == "rented"
    draft = staff_client.post(f"{BASE}listings/{listing.pk}/unpublish/")
    assert draft.status_code == 200
    assert draft.data["status"] == "draft"
    assert len(draft.data["warnings"]) == 1


def test_create_sign_twice_is_409(staff_client, make_listing):
    listing = make_listing()
    first, action = staff_post(staff_client, f"listings/{listing.pk}/create-sign/")
    assert first.status_code == 200, first.data
    assert len(first.data["signs"]) == 1
    assert action.action == "listings.create_sign"
    second = staff_client.post(f"{BASE}listings/{listing.pk}/create-sign/")
    assert second.status_code == 409
    assert second.data["code"] == "action_refused"
    assert GateSign.objects.filter(listing=listing).count() == 1


def test_create_sign_refused_for_draft(staff_client, make_listing):
    listing = make_listing(status=Listing.Status.DRAFT)
    response = staff_client.post(f"{BASE}listings/{listing.pk}/create-sign/")
    assert response.status_code == 409


def test_favourites_are_listed(staff_client, make_listing, tenant):
    from listings.models import Favourite

    listing = make_listing()
    Favourite.objects.create(user=tenant, listing=listing)
    data = staff_client.get(f"{BASE}listings/favourites/", {"listing": listing.pk}).data
    assert data["count"] == 1
    assert data["results"][0]["listing_title"] == listing.title
