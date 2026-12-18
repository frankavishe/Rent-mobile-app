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


class NotScout(Exception):
    """The chosen user is not an active scout (400 `not_scout`)."""

    code = "not_scout"

    def __init__(self, detail="Choose an active scout."):
        super().__init__(detail)
        self.detail = detail


ASSIGNABLE_STATUSES = ("new", "assigned")


def assign_scout(landlord_request, scout, staff):
    """Staff assign (or reassign) a scout to an open `new`/`assigned` request.

    Raises NotScout, or ReviewRefused when the request is closed or past assignment. The passed
    instance is updated in place too, so a caller that saves it (the admin) keeps the new state.
    """
    from django.db import transaction

    if scout is None or getattr(scout, "role", None) != "scout" or not scout.is_active:
        raise NotScout()
    with transaction.atomic():
        locked = LandlordRequest.objects.select_for_update().get(pk=landlord_request.pk)
        if locked.closed or locked.status not in ASSIGNABLE_STATUSES:
            raise ReviewRefused(
                f"Only open new or assigned requests can be assigned (this one is {locked.status})."
            )
        locked.assigned_scout = scout
        locked.assigned_at = timezone.now()
        locked.status = LandlordRequest.Status.ASSIGNED
        locked.save(update_fields=["assigned_scout", "assigned_at", "status", "updated_at"])
    for field in ("assigned_scout", "assigned_at", "status", "updated_at"):
        setattr(landlord_request, field, getattr(locked, field))
    return landlord_request


def close_as_rejected(landlord_request, reason):
    """Staff close a request (e.g. landlord withdrew); it accepts no more visits (T049).

    Approved requests can't be closed (returns False). Any draft listing stays a draft.
    """
    if landlord_request.status == LandlordRequest.Status.APPROVED:
        return False
    landlord_request.closed = True
    landlord_request.status = LandlordRequest.Status.REJECTED
    landlord_request.rejection_reason = reason[:300]
    landlord_request.save(update_fields=["closed", "status", "rejection_reason", "updated_at"])
    return True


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


def submit_visit(scout, request_id, data, *, videos, posters, photos, consent_slip=None):
    """Create or update the visit and its draft listing in one transaction (FR-016, R7, R8).

    `data` is validated `VisitSubmitSerializer` data. `consent_slip` is an optional photo of a signed
    paper slip, used only when no SMS consent exists (FR-020a). Returns `(visit, created)`; `created` is
    False for an idempotent retry with an already processed `client_visit_id`.
    """
    from django.db import transaction

    from listings.models import Landlord, Listing, ListingMedia

    from .models import LandlordConsent, ScoutVisit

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

        consent = LandlordConsent.objects.filter(request=landlord_request).first()
        if consent is None and consent_slip is None:
            raise VisitRejected("consent_required", "Record the landlord's consent before submitting.")
        if consent_slip is not None and (consent is None or consent.method == LandlordConsent.Method.MANUAL):
            _check_extensions(
                [consent_slip], IMAGE_EXTENSIONS, "consent_slip", "The consent slip must be a JPG or PNG photo."
            )
        else:
            consent_slip = None  # SMS consent exists: a slip adds nothing.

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

        if consent_slip is not None:
            _record_manual_consent(scout, landlord_request, consent, consent_slip)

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


def _record_manual_consent(scout, landlord_request, consent, slip):
    """Store the slip privately; staff must confirm it before approval (FR-020a, R4)."""
    from django.db import transaction

    from .models import LandlordConsent

    if consent is None:
        consent = LandlordConsent(
            request=landlord_request, method=LandlordConsent.Method.MANUAL,
            collected_by=scout, phone=landlord_request.contact_phone,
        )
    elif consent.slip_photo:
        # Remove the replaced slip only once the new one is committed.
        old_name, storage = consent.slip_photo.name, consent.slip_photo.storage
        transaction.on_commit(lambda: storage.delete(old_name))
    consent.collected_by = scout
    consent.collected_at = timezone.now()
    consent.consent_text_version = settings.CONSENT_TEXT_VERSION
    # A new slip needs a fresh staff check.
    consent.confirmed_by = None
    consent.confirmed_at = None
    consent.slip_photo.save(slip.name, slip, save=False)
    consent.save()
    return consent


# --- US3: landlord consent by SMS code (T039) ---

CONSENT_MESSAGE = (
    "Digital Dalali: msimbo wa ridhaa ni {code}. Ukiutoa, unakubali chumba chako kitangazwe; "
    "simu na anwani kamili hubaki siri. / Consent code {code}: sharing it lets Digital Dalali "
    "list your room; your phone and exact address stay private."
)


class ConsentAlreadyRecorded(Exception):
    """The request already has a consent record (409)."""


def _assigned_open_request(scout, request_id):
    landlord_request = LandlordRequest.objects.filter(pk=request_id, assigned_scout=scout).first()
    if landlord_request is None:
        raise NotAssigned()
    if landlord_request.closed:
        raise RequestClosed()
    return landlord_request


def send_consent_code(scout, request_id):
    """SMS a consent code to the request's contact phone; `assigned → visited` (FR-018, FR-003).

    Raises NotAssigned, RequestClosed, ConsentAlreadyRecorded or accounts.otp.OtpRateLimited.
    """
    from accounts.models import OTPCode
    from accounts.otp import issue_code

    from .models import LandlordConsent

    landlord_request = _assigned_open_request(scout, request_id)
    if LandlordConsent.objects.filter(request=landlord_request).exists():
        raise ConsentAlreadyRecorded()
    issue_code(
        landlord_request.contact_phone,
        purpose=OTPCode.Purpose.CONSENT,
        subject_id=landlord_request.pk,
        message=CONSENT_MESSAGE,
    )
    if landlord_request.status == LandlordRequest.Status.ASSIGNED:
        landlord_request.status = LandlordRequest.Status.VISITED
        landlord_request.save(update_fields=["status", "updated_at"])
    return landlord_request.contact_phone


def verify_consent_code(scout, request_id, code):
    """Check the code and record SMS consent (FR-019, FR-020). Idempotent once recorded.

    Raises NotAssigned, RequestClosed or an accounts.otp.OtpError.
    """
    from accounts.models import OTPCode
    from accounts.otp import check_code

    from .models import LandlordConsent

    landlord_request = _assigned_open_request(scout, request_id)
    existing = LandlordConsent.objects.filter(request=landlord_request).first()
    if existing is not None:
        return existing
    # Not inside a transaction: a wrong code must keep its attempt count when we raise.
    check_code(
        landlord_request.contact_phone, code, OTPCode.Purpose.CONSENT, subject_id=landlord_request.pk
    )
    consent, _ = LandlordConsent.objects.get_or_create(
        request=landlord_request,
        defaults={
            "method": LandlordConsent.Method.SMS,
            "phone": landlord_request.contact_phone,
            "collected_by": scout,
            "collected_at": timezone.now(),
            "consent_text_version": settings.CONSENT_TEXT_VERSION,
        },
    )
    return consent


def release_assignments(user):
    """Role revoked: open assignments go back to New with no assignee (R2, T028)."""
    return LandlordRequest.objects.filter(
        assigned_scout=user,
        closed=False,
        status__in=[LandlordRequest.Status.ASSIGNED, LandlordRequest.Status.VISITED],
    ).update(status=LandlordRequest.Status.NEW, assigned_scout=None, assigned_at=None)


# --- US4: staff review (T047) ---


class ReviewRefused(Exception):
    """A staff review action can't be applied; the message is shown in the admin."""


def approve_visit(visit, staff):
    """Publish the visit's listing with its verification metadata (FR-021, FR-022, FR-024).

    Accepts a `submitted` visit, or an `approved` one whose listing was unpublished back to draft
    (re-approval: checks re-run, the payout entry is reused). Raises ReviewRefused.
    """
    from django.db import transaction

    from listings.models import Listing, ListingMedia

    from .models import LandlordConsent, ScoutPayout, ScoutSettings, ScoutVisit

    with transaction.atomic():
        visit = ScoutVisit.objects.select_for_update().select_related("request", "listing").get(pk=visit.pk)
        landlord_request, listing = visit.request, visit.listing

        reapproval = visit.status == ScoutVisit.Status.APPROVED and listing.status == Listing.Status.DRAFT
        if visit.status != ScoutVisit.Status.SUBMITTED and not reapproval:
            raise ReviewRefused(f"Only submitted visits can be approved (this one is {visit.status}).")
        if landlord_request.closed:
            raise ReviewRefused("The request is closed.")
        consent = LandlordConsent.objects.filter(request=landlord_request).first()
        if consent is None:
            raise ReviewRefused("No landlord consent is recorded.")
        if not consent.is_valid_for_approval:
            raise ReviewRefused("Confirm the landlord's consent slip first.")
        if not listing.media.filter(kind=ListingMedia.Kind.VIDEO).exists():
            raise ReviewRefused("The listing has no walkthrough video.")

        listing.mark_verified(staff)
        listing.verified_scout = visit.scout
        listing.verified_location = visit.capture_point
        listing.verified_captured_at = visit.captured_at
        listing.save(update_fields=["verified_scout", "verified_location", "verified_captured_at", "updated_at"])

        visit.status = ScoutVisit.Status.APPROVED
        visit.reviewed_by = staff
        visit.reviewed_at = timezone.now()
        visit.rejection_reason = ""
        visit.save(update_fields=["status", "reviewed_by", "reviewed_at", "rejection_reason"])

        landlord_request.status = LandlordRequest.Status.APPROVED
        landlord_request.rejection_reason = ""
        landlord_request.save(update_fields=["status", "rejection_reason", "updated_at"])

        # One entry per listing; re-approval keeps the original amount (FR-024, T052).
        ScoutPayout.objects.get_or_create(
            listing=listing,
            defaults={"scout": visit.scout, "amount_tsh": ScoutSettings.current().payout_rate_tsh},
        )
        return visit


def reject_visit(visit, staff, reason):
    """Send the visit back to the scout with a reason; the listing stays a draft (FR-023)."""
    from django.db import transaction

    from .models import ScoutVisit

    reason = (reason or "").strip()[:300]
    if not reason:
        raise ReviewRefused("A rejection reason is required.")
    with transaction.atomic():
        visit = ScoutVisit.objects.select_for_update().select_related("request").get(pk=visit.pk)
        if visit.status != ScoutVisit.Status.SUBMITTED:
            raise ReviewRefused(f"Only submitted visits can be rejected (this one is {visit.status}).")
        visit.status = ScoutVisit.Status.REJECTED
        visit.reviewed_by = staff
        visit.reviewed_at = timezone.now()
        visit.rejection_reason = reason
        visit.save(update_fields=["status", "reviewed_by", "reviewed_at", "rejection_reason"])
        landlord_request = visit.request
        landlord_request.status = LandlordRequest.Status.REJECTED
        landlord_request.save(update_fields=["status", "updated_at"])
        return visit


def confirm_manual_consent(consent, staff):
    """Staff checked the signed paper slip (FR-020a)."""
    from .models import LandlordConsent

    if consent.method != LandlordConsent.Method.MANUAL or not consent.slip_photo:
        raise ReviewRefused("Only manual consent with a slip photo needs confirmation.")
    consent.confirmed_by = staff
    consent.confirmed_at = timezone.now()
    consent.save(update_fields=["confirmed_by", "confirmed_at"])
    return consent


# --- US5: payouts (T052) ---


def mark_paid(entries, staff):
    """Mark pending entries paid; returns how many changed (FR-025)."""
    from .models import ScoutPayout

    return ScoutPayout.objects.filter(
        pk__in=[e.pk for e in entries], status=ScoutPayout.Status.PENDING
    ).update(status=ScoutPayout.Status.PAID, paid_at=timezone.now(), paid_by=staff)


def revert_payout(entry, staff, reason):
    """Paid → pending, only with a reason (FR-025)."""
    from .models import ScoutPayout

    reason = (reason or "").strip()[:300]
    if not reason:
        raise ReviewRefused("A reason is required to revert a payment.")
    if entry.status != ScoutPayout.Status.PAID:
        raise ReviewRefused("Only paid entries can be reverted.")
    entry.status = ScoutPayout.Status.PENDING
    entry.paid_at = None
    entry.paid_by = None
    entry.reverted_reason = reason
    entry.save(update_fields=["status", "paid_at", "paid_by", "reverted_reason"])
    return entry
