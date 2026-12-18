"""Staff serializers for landlord requests, scout visits, consent and scout payouts (T066).

The pin, the capture point and the contact phones are private: these serializers are only
reachable behind `IsStaff`.
"""

from django.conf import settings
from rest_framework import serializers

from accounts.models import User
from listings.models import Listing, ListingMedia
from scouting.models import LandlordConsent, LandlordRequest, ScoutPayout, ScoutVisit

from .listings import LatLngField, MediaSerializer, _user_brief


def _consent_of(landlord_request):
    try:
        return landlord_request.consent
    except LandlordConsent.DoesNotExist:
        return None


def _visit_of(landlord_request):
    try:
        return landlord_request.visit
    except ScoutVisit.DoesNotExist:
        return None


def _listing_brief(listing):
    if listing is None:
        return None
    return {"id": listing.pk, "title": listing.title, "status": listing.status}


class ScoutBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "full_name", "phone", "role", "is_active"]


# --- Landlord requests ---------------------------------------------------------------------------


def request_allowed_actions(landlord_request) -> list[str]:
    actions = []
    if landlord_request.closed:
        return actions
    if landlord_request.status in ("new", "assigned"):
        actions.append("assign")
    if landlord_request.status != LandlordRequest.Status.APPROVED:
        actions.append("close_rejected")
    return actions


class LandlordRequestSerializer(serializers.ModelSerializer):
    pin = LatLngField(read_only=True)
    requester = serializers.SerializerMethodField()
    assigned_scout = serializers.SerializerMethodField()
    visit_id = serializers.SerializerMethodField()
    allowed_actions = serializers.SerializerMethodField()

    class Meta:
        model = LandlordRequest
        fields = [
            "id", "status", "pin", "requester", "contact_phone", "listing_type", "note",
            "assigned_scout", "assigned_at", "possible_duplicate", "closed", "rejection_reason",
            "visit_id", "allowed_actions", "created_at", "updated_at",
        ]

    def get_requester(self, obj):
        user = obj.requester
        return {"id": user.pk, "full_name": user.full_name or f"User #{user.pk}", "phone": user.phone}

    def get_assigned_scout(self, obj):
        return _user_brief(obj.assigned_scout)

    def get_visit_id(self, obj):
        visit = _visit_of(obj)
        return visit.pk if visit else None

    def get_allowed_actions(self, obj):
        return request_allowed_actions(obj)


class AssignSerializer(serializers.Serializer):
    scout = serializers.IntegerField()


# --- Visits --------------------------------------------------------------------------------------


def _consent_method(visit):
    consent = _consent_of(visit.request)
    return consent.method if consent else None


def visit_allowed_actions(visit) -> list[str]:
    """Mirror the checks in `approve_visit`, `reject_visit` and `confirm_manual_consent`."""
    actions = []
    landlord_request = visit.request
    consent = _consent_of(landlord_request)
    reapproval = (
        visit.status == ScoutVisit.Status.APPROVED and visit.listing.status == Listing.Status.DRAFT
    )
    if (visit.status == ScoutVisit.Status.SUBMITTED or reapproval) and not landlord_request.closed:
        if consent is not None and consent.is_valid_for_approval:
            actions.append("approve")
    if visit.status == ScoutVisit.Status.SUBMITTED:
        actions.append("reject")
    if (
        consent is not None and consent.method == LandlordConsent.Method.MANUAL
        and consent.slip_photo and consent.confirmed_at is None
    ):
        actions.append("confirm_consent")
    return actions


class ScoutVisitListSerializer(serializers.ModelSerializer):
    request_id = serializers.IntegerField(read_only=True)
    scout = serializers.SerializerMethodField()
    listing = serializers.SerializerMethodField()
    consent_method = serializers.SerializerMethodField()

    class Meta:
        model = ScoutVisit
        fields = [
            "id", "request_id", "scout", "listing", "status", "distance_m", "location_mismatch",
            "is_mocked_location", "consent_method", "received_at",
        ]

    def get_scout(self, obj):
        return _user_brief(obj.scout)

    def get_listing(self, obj):
        return _listing_brief(obj.listing)

    def get_consent_method(self, obj):
        return _consent_method(obj)


class ScoutVisitDetailSerializer(ScoutVisitListSerializer):
    media = serializers.SerializerMethodField()
    pin = serializers.SerializerMethodField()
    capture_point = LatLngField(read_only=True)
    match_radius_m = serializers.SerializerMethodField()
    checklist = serializers.SerializerMethodField()
    consent = serializers.SerializerMethodField()
    reviewed_by = serializers.SerializerMethodField()
    allowed_actions = serializers.SerializerMethodField()

    class Meta(ScoutVisitListSerializer.Meta):
        fields = [
            *ScoutVisitListSerializer.Meta.fields,
            "media", "pin", "capture_point", "capture_accuracy_m", "captured_at",
            "mismatch_explanation", "match_radius_m", "checklist", "consent", "reviewed_by",
            "reviewed_at", "rejection_reason", "allowed_actions",
        ]

    def get_media(self, obj):
        media = ListingMedia.objects.filter(listing_id=obj.listing_id).order_by("order", "pk")
        return MediaSerializer(media, many=True, context=self.context).data

    def get_pin(self, obj):
        return LatLngField().to_representation(obj.request.pin)

    def get_match_radius_m(self, obj):
        return int(settings.SCOUT_MATCH_RADIUS_M)

    def get_checklist(self, obj):
        listing = obj.listing
        return {
            "title": listing.title,
            "description": listing.description,
            "listing_type": listing.listing_type,
            "neighbourhood": listing.neighborhood.name if listing.neighborhood_id else None,
            "rent_tsh": listing.rent_tsh,
            "advance_months": listing.advance_months,
            "luku_meter": listing.luku_meter,
            "water_source": listing.water_source,
            "water_tank": listing.water_tank,
            "amenities": listing.amenities,
            "landmark": listing.landmark,
            "landlord_name": listing.landlord.full_name if listing.landlord_id else "",
        }

    def get_consent(self, obj):
        consent = _consent_of(obj.request)
        if consent is None:
            return None
        manual = consent.method == LandlordConsent.Method.MANUAL
        return {
            "consent_id": consent.pk,
            "method": consent.method,
            "collected_at": consent.collected_at,
            "collected_by": _user_brief(consent.collected_by),
            "verified_at": consent.confirmed_at if manual else consent.collected_at,
            "confirmed_by": _user_brief(consent.confirmed_by),
            "slip_available": bool(consent.slip_photo),
            "needs_confirmation": manual and consent.confirmed_at is None,
        }

    def get_reviewed_by(self, obj):
        return _user_brief(obj.reviewed_by)

    def get_allowed_actions(self, obj):
        return visit_allowed_actions(obj)


# --- Payouts -------------------------------------------------------------------------------------


class ScoutPayoutSerializer(serializers.ModelSerializer):
    scout = serializers.SerializerMethodField()
    listing = serializers.SerializerMethodField()
    paid_by = serializers.SerializerMethodField()
    allowed_actions = serializers.SerializerMethodField()

    class Meta:
        model = ScoutPayout
        fields = [
            "id", "scout", "listing", "amount_tsh", "status", "created_at", "paid_at", "paid_by",
            "reverted_reason", "allowed_actions",
        ]

    def get_scout(self, obj):
        return _user_brief(obj.scout)

    def get_listing(self, obj):
        return _listing_brief(obj.listing)

    def get_paid_by(self, obj):
        return _user_brief(obj.paid_by)

    def get_allowed_actions(self, obj):
        return ["mark_paid"] if obj.status == ScoutPayout.Status.PENDING else ["revert"]


class MarkPaidSerializer(serializers.Serializer):
    ids = serializers.ListField(child=serializers.IntegerField(), min_length=1, max_length=100)
