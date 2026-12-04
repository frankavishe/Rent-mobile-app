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


# --- US2: scout visit submission (T026) ---


class NotAssigned(Exception):
    """The request doesn't exist or isn't assigned to this scout (404)."""


class RequestClosed(Exception):
    """Staff closed the request; it accepts no visits (409)."""


class AlreadyApproved(Exception):
    """The visit was approved; nothing more to submit (409)."""


class VisitRejected(Exception):
    """A submission rule failed; `code` is the machine-readable error (400)."""

    def __init__(self, code, detail, field=None):
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.field = field


def _distance_m(pin, capture_point):
    # Geography cast: metres on the spheroid, not degrees.
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT ST_Distance(ST_GeomFromEWKT(%s)::geography, ST_GeomFromEWKT(%s)::geography)",
            [pin.ewkt, capture_point.ewkt],
        )
        return int(round(cursor.fetchone()[0]))


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def _check_extensions(files, allowed, field, message):
    from pathlib import Path

    for f in files:
        if Path(f.name or "").suffix.lower() not in allowed:
            raise VisitRejected("invalid", message, field)


def visit_result(visit):
    return {
        "visit_id": visit.pk,
        "status": visit.status,
        "distance_m": visit.distance_m,
        "location_mismatch": visit.location_mismatch,
    }


def submit_visit(scout, request_id, data, *, videos, posters, photos):
    """Create or update the visit and its draft listing in one transaction (FR-016, R7, R8).

    `data` is validated `VisitSubmitSerializer` data. Returns `(visit, created)`; `created` is False for an
    idempotent retry with an already processed `client_visit_id`.
    """
    from django.db import transaction

    from listings.models import Landlord, Listing, ListingMedia

    from .models import ScoutVisit

    with transaction.atomic():
        landlord_request = (
            LandlordRequest.objects.select_for_update()
            .filter(pk=request_id, assigned_scout=scout)
            .first()
        )
        if landlord_request is None:
            raise NotAssigned()

        existing = ScoutVisit.objects.filter(client_visit_id=data["client_visit_id"]).first()
        if existing is not None:
            if existing.request_id != landlord_request.pk:
                raise VisitRejected("invalid", "client_visit_id already used.", "client_visit_id")
            return existing, False

        if landlord_request.closed:
            raise RequestClosed()
        visit = ScoutVisit.objects.filter(request=landlord_request).first()
        if visit is not None and visit.status == ScoutVisit.Status.APPROVED:
            raise AlreadyApproved()

        if not hasattr(landlord_request, "consent"):
            raise VisitRejected("consent_required", "Record the landlord's consent before submitting.")

        if not videos:
            raise VisitRejected("video_required", "Record at least one walkthrough video.")
        if len(videos) > settings.SCOUT_MAX_VIDEOS:
            raise VisitRejected(
                "invalid", f"At most {settings.SCOUT_MAX_VIDEOS} videos.", "video"
            )
        if len(posters) != len(videos):
            raise VisitRejected("invalid", "Send one poster image per video.", "video_poster")
        if len(photos) > settings.SCOUT_MAX_PHOTOS:
            raise VisitRejected("invalid", f"At most {settings.SCOUT_MAX_PHOTOS} photos.", "photo")
        _check_extensions(videos, {".mp4"}, "video", "Videos must be MP4.")
        _check_extensions(posters, IMAGE_EXTENSIONS, "video_poster", "Posters must be JPG or PNG.")
        _check_extensions(photos, IMAGE_EXTENSIONS, "photo", "Photos must be JPG, PNG or WEBP.")

        capture_point = Point(data["capture_lng"], data["capture_lat"], srid=4326)
        distance_m = _distance_m(landlord_request.pin, capture_point)
        mismatch = distance_m > settings.SCOUT_MATCH_RADIUS_M
        explanation = (data.get("mismatch_explanation") or "").strip()
        if mismatch and not explanation:
            raise VisitRejected(
                "mismatch_explanation_required",
                f"You were {distance_m} m from the pin. Explain why, or record again on site.",
            )

        listing_fields = {
            "title": data["title"],
            "description": data.get("description", ""),
            "listing_type": data["listing_type"],
            "neighborhood": data["neighborhood"],
            "rent_tsh": data["rent_tsh"],
            "advance_months": data["advance_months"],
            "luku_meter": data["luku_meter"],
            "water_source": data["water_source"],
            "water_tank": data["water_tank"],
            "amenities": data.get("amenities", []),
            "landmark": data.get("landmark", ""),
            "location": landlord_request.pin,
        }
        if visit is None:
            landlord = Landlord.objects.create(
                full_name=data["landlord_name"], phone=landlord_request.contact_phone
            )
            listing = Listing.objects.create(landlord=landlord, **listing_fields)
        else:
            listing = visit.listing
            landlord = listing.landlord
            landlord.full_name = data["landlord_name"]
            landlord.phone = landlord_request.contact_phone
            landlord.save(update_fields=["full_name", "phone"])
            for key, value in listing_fields.items():
                setattr(listing, key, value)
            listing.save()
            for media in listing.media.all():
                media.file.delete(save=False)
                if media.thumbnail:
                    media.thumbnail.delete(save=False)
                media.delete()

        order = 0
        for video, poster in zip(videos, posters):
            media = ListingMedia(listing=listing, kind=ListingMedia.Kind.VIDEO, order=order)
            media.file.save(video.name, video, save=False)
            media.thumbnail.save(poster.name, poster, save=False)
            media.full_clean(exclude=["listing"])
            media.save()
            order += 1
        for photo in photos:
            media = ListingMedia(listing=listing, kind=ListingMedia.Kind.PHOTO, order=order, file=photo)
            media.full_clean(exclude=["listing", "thumbnail"])
            media.save()
            order += 1

        now = timezone.now()
        visit_fields = {
            "scout": scout,
            "listing": listing,
            "client_visit_id": data["client_visit_id"],
            "capture_point": capture_point,
            "capture_accuracy_m": data["capture_accuracy_m"],
            "captured_at": data["captured_at"],
            "received_at": now,
            "is_mocked_location": data.get("is_mocked_location", False),
            "distance_m": distance_m,
            "location_mismatch": mismatch,
            "mismatch_explanation": explanation if mismatch else "",
            "status": ScoutVisit.Status.SUBMITTED,
            "reviewed_by": None,
            "reviewed_at": None,
            "rejection_reason": "",
        }
        visit, _ = ScoutVisit.objects.update_or_create(
            request=landlord_request, defaults=visit_fields
        )

        landlord_request.status = LandlordRequest.Status.SUBMITTED
        landlord_request.rejection_reason = ""
        landlord_request.save(update_fields=["status", "rejection_reason", "updated_at"])
        return visit, True


def release_assignments(user):
    """Role revoked: open assignments go back to New with no assignee (R2, T028)."""
    return LandlordRequest.objects.filter(
        assigned_scout=user,
        closed=False,
        status__in=[LandlordRequest.Status.ASSIGNED, LandlordRequest.Status.VISITED],
    ).update(status=LandlordRequest.Status.NEW, assigned_scout=None, assigned_at=None)
