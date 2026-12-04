"""Scouting business rules. Views stay thin; everything that changes state lives here."""
from datetime import timedelta

from django.conf import settings
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.utils import timezone

from .models import LandlordRequest

DUPLICATE_RADIUS_M = 50
DUPLICATE_WINDOW = timedelta(days=30)


class RequestRateLimited(Exception):
    """More than LANDLORD_REQUESTS_PER_DAY requests in the last 24 hours (FR-005)."""


def create_request(user, *, lat, lng, contact_phone=None, listing_type="", note=""):
    now = timezone.now()
    recent = LandlordRequest.objects.filter(
        requester=user, created_at__gte=now - timedelta(hours=24)
    ).count()
    if recent >= settings.LANDLORD_REQUESTS_PER_DAY:
        raise RequestRateLimited()

    pin = Point(lng, lat, srid=4326)
    # distance_lte on a 4326 geometry uses a spheroid distance in metres (dwithin would take degrees).
    possible_duplicate = LandlordRequest.objects.filter(
        closed=False,
        created_at__gte=now - DUPLICATE_WINDOW,
        pin__distance_lte=(pin, D(m=DUPLICATE_RADIUS_M)),
    ).exists()

    return LandlordRequest.objects.create(
        requester=user,
        contact_phone=contact_phone or user.phone,
        pin=pin,
        listing_type=listing_type or "",
        note=note or "",
        possible_duplicate=possible_duplicate,
    )


def close_as_rejected(landlord_request, reason):
    """Staff close a request (e.g. landlord withdrew). Blocks further visits (T049 extends)."""
    landlord_request.closed = True
    landlord_request.status = LandlordRequest.Status.REJECTED
    landlord_request.rejection_reason = reason[:300]
    landlord_request.save(update_fields=["closed", "status", "rejection_reason", "updated_at"])
