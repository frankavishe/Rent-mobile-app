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


@pytest.fixture(autouse=True)
def _test_settings(settings, tmp_path):
    settings.SMS_BACKEND = "accounts.sms.LocmemSmsBackend"
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.PRIVATE_MEDIA_ROOT = tmp_path / "private"
    LocmemSmsBackend.outbox.clear()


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
