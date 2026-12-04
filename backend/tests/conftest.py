from io import BytesIO

import pytest
from django.contrib.gis.geos import Point
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import User
from accounts.sms import LocmemSmsBackend
from listings.models import Landlord, Listing, ListingMedia, Neighborhood
from viewings.messaging import LocmemWhatsAppBackend


@pytest.fixture(autouse=True)
def _test_settings(settings, tmp_path):
    settings.SMS_BACKEND = "accounts.sms.LocmemSmsBackend"
    settings.WHATSAPP_BACKEND = "viewings.messaging.LocmemWhatsAppBackend"
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.PRIVATE_MEDIA_ROOT = tmp_path / "private"
    LocmemSmsBackend.outbox.clear()
    LocmemWhatsAppBackend.outbox.clear()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def tenant(db):
    return User.objects.create_user("+255712345678")


@pytest.fixture
def tenant_client(api_client, tenant):
    api_client.force_authenticate(tenant)
    return api_client


@pytest.fixture
def staff(db):
    return User.objects.create_superuser("+255700000001", password="staff-pass-123")


@pytest.fixture
def sinza_mori(db):
    return Neighborhood.objects.create(
        name="Sinza Mori", slug="sinza-mori", ward="Sinza", district="Ubungo",
        center=Point(39.2249, -6.7765),
    )


@pytest.fixture
def kinondoni_studio(db):
    return Neighborhood.objects.create(
        name="Kinondoni Studio", slug="kinondoni-studio", ward="Kinondoni",
        district="Kinondoni", center=Point(39.2600, -6.7790),
    )


@pytest.fixture
def landlord(db):
    return Landlord.objects.create(full_name="Mzee Juma Bakari", phone="+255754111222")


def make_image(name="photo.jpg", size=(800, 600)):
    buf = BytesIO()
    Image.new("RGB", size, (200, 120, 60)).save(buf, format="JPEG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")


@pytest.fixture
def make_listing(db, sinza_mori, landlord, staff):
    def _make(
        status=Listing.Status.VERIFIED, neighborhood=None, listing_type="master",
        rent_tsh=150_000, with_media=True, verified_at=None, **extra,
    ):
        listing = Listing.objects.create(
            title=extra.pop("title", "Master room"),
            listing_type=listing_type,
            rent_tsh=rent_tsh,
            neighborhood=neighborhood or sinza_mori,
            landlord=landlord,
            location=extra.pop("location", Point(39.224987, -6.776543)),
            landmark=extra.pop("landmark", "3 mins from Shekilango Rd"),
            amenities=extra.pop("amenities", ["tiles", "private_toilet"]),
            **extra,
        )
        if with_media:
            ListingMedia.objects.create(listing=listing, kind="photo", file=make_image(), order=0)
        if status == Listing.Status.VERIFIED:
            listing.status = status
            listing.verified_by = staff
            listing.verified_at = verified_at or timezone.now()
            listing.save()
        elif status != Listing.Status.DRAFT:
            listing.status = status
            listing.save()
        return listing

    return _make


# --- Phase 2: scouts and landlord requests ---

# Request pin in Sinza Mori; ~20 m from the neighbourhood centre.
REQUEST_PIN = Point(39.2250, -6.7766)


def make_video(name="walkthrough.mp4"):
    """Tiny fake MP4: the server only checks extension and size, not codec."""
    return SimpleUploadedFile(name, b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64, content_type="video/mp4")


@pytest.fixture
def scout(db):
    return User.objects.create_user("+255711000002", role=User.Role.SCOUT)


@pytest.fixture
def other_scout(db):
    return User.objects.create_user("+255711000003", role=User.Role.SCOUT)


@pytest.fixture
def scout_client(scout):
    client = APIClient()
    client.force_authenticate(scout)
    return client


@pytest.fixture
def make_request(db, tenant):
    from scouting.models import LandlordRequest

    def _make(requester=None, pin=None, scout=None, **extra):
        status = extra.pop(
            "status",
            LandlordRequest.Status.ASSIGNED if scout else LandlordRequest.Status.NEW,
        )
        return LandlordRequest.objects.create(
            requester=requester or tenant,
            contact_phone=extra.pop("contact_phone", "+255754111222"),
            pin=pin or REQUEST_PIN,
            listing_type=extra.pop("listing_type", "master"),
            status=status,
            assigned_scout=scout,
            assigned_at=timezone.now() if scout else None,
            **extra,
        )

    return _make


@pytest.fixture
def assigned_request(make_request, scout, sinza_mori):
    return make_request(scout=scout)


@pytest.fixture
def sms_consent(assigned_request, scout):
    from scouting.models import LandlordConsent

    return LandlordConsent.objects.create(
        request=assigned_request, method=LandlordConsent.Method.SMS,
        phone=assigned_request.contact_phone, collected_by=scout,
        collected_at=timezone.now(), consent_text_version="v1",
    )


def offset_point(point, north_m=0.0):
    """A point `north_m` metres north of `point` (1° latitude ≈ 110,574 m near the equator)."""
    return Point(point.x, point.y + north_m / 110_574.0, srid=4326)


def visit_payload(videos=1, photos=1, capture=None, **overrides):
    """Multipart body for POST /scout/assignments/{id}/visit/ (contracts/api.md)."""
    import uuid

    capture = capture or REQUEST_PIN
    data = {
        "client_visit_id": str(uuid.uuid4()),
        "capture_lat": capture.y,
        "capture_lng": capture.x,
        "capture_accuracy_m": 12,
        "captured_at": "2026-12-04T09:30:00+03:00",
        "is_mocked_location": "false",
        "title": "Master room, Sinza Mori",
        "description": "Tiled, own toilet",
        "landlord_name": "Mama Rehema",
        "listing_type": "master",
        "neighborhood": "sinza-mori",
        "rent_tsh": 180000,
        "advance_months": 6,
        "luku_meter": "own",
        "water_source": "shared_tap",
        "water_tank": "true",
        "amenities": ["tiles", "private_toilet"],
        "landmark": "Near Shekilango Rd",
        "video": [make_video(f"walk{i}.mp4") for i in range(videos)],
        "video_poster": [make_image(f"poster{i}.jpg") for i in range(videos)],
        "photo": [make_image(f"room{i}.jpg") for i in range(photos)],
    }
    data.update(overrides)
    return data


# --- Phase 3: viewings ---


@pytest.fixture
def named_tenant(tenant):
    tenant.full_name = "Asha Mwinyi"
    tenant.save(update_fields=["full_name"])
    return tenant


@pytest.fixture
def named_client(api_client, named_tenant):
    api_client.force_authenticate(named_tenant)
    return api_client


@pytest.fixture
def make_window(db):
    from datetime import time

    from viewings.models import VisitingWindow

    def _make(listing, weekday, start=time(9), end=time(12)):
        return VisitingWindow.objects.create(
            listing=listing, weekday=weekday, start_time=start, end_time=end
        )

    return _make


@pytest.fixture
def bookable_listing(make_listing, make_window):
    """Verified listing open for viewings every day 08:00–20:00 (Dar es Salaam time)."""
    from datetime import time

    listing = make_listing(title="Master room near Shekilango")
    for weekday in range(7):
        make_window(listing, weekday, time(8), time(20))
    return listing


def local_at(days_ahead, hour, minute=0):
    """Aware datetime ``days_ahead`` days from today at hour:minute, Dar es Salaam time."""
    from datetime import datetime, timedelta

    day = timezone.localdate() + timedelta(days=days_ahead)
    return timezone.make_aware(datetime(day.year, day.month, day.day, hour, minute))
