from django.contrib.gis.db.models.functions import Distance
from rest_framework import serializers

from accounts.serializers import PhoneField
from listings.models import Listing, Neighborhood

from .models import LandlordRequest, ScoutPayout


class LandlordRequestCreateSerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lng = serializers.FloatField(min_value=-180, max_value=180)
    contact_phone = PhoneField(required=False, allow_blank=True)
    listing_type = serializers.ChoiceField(
        choices=Listing.ListingType.choices, required=False, allow_blank=True
    )
    note = serializers.CharField(max_length=300, required=False, allow_blank=True)

    def to_internal_value(self, data):
        # An empty phone means "use my own number"; don't run it through normalization.
        if hasattr(data, "get") and data.get("contact_phone") in ("", None):
            data = {k: v for k, v in data.items() if k != "contact_phone"}
        return super().to_internal_value(data)


class MyRequestSerializer(serializers.ModelSerializer):
    """The requester's own view. Never includes scout identity (contracts/api.md)."""

    lat = serializers.SerializerMethodField()
    lng = serializers.SerializerMethodField()

    class Meta:
        model = LandlordRequest
        fields = [
            "id", "status", "listing_type", "note", "contact_phone", "lat", "lng",
            "created_at", "rejection_reason",
        ]

    def get_lat(self, obj):
        return obj.pin.y

    def get_lng(self, obj):
        return obj.pin.x


class AssignmentSerializer(serializers.ModelSerializer):
    """A request as its assigned scout sees it: exact pin and contact phone (FR-010). Scout-only."""

    pin_lat = serializers.SerializerMethodField()
    pin_lng = serializers.SerializerMethodField()
    area = serializers.SerializerMethodField()
    consent = serializers.SerializerMethodField()
    rejection_reason = serializers.SerializerMethodField()

    class Meta:
        model = LandlordRequest
        fields = [
            "id", "status", "contact_phone", "listing_type", "note", "pin_lat", "pin_lng", "area",
            "consent", "rejection_reason", "assigned_at",
        ]

    def get_pin_lat(self, obj):
        return obj.pin.y

    def get_pin_lng(self, obj):
        return obj.pin.x

    def get_area(self, obj):
        nearest = (
            Neighborhood.objects.annotate(d=Distance("center", obj.pin)).order_by("d").first()
        )
        return nearest.name if nearest else None

    def get_consent(self, obj):
        consent = getattr(obj, "consent", None)
        if consent is None:
            return None
        return {"method": consent.method, "collected_at": consent.collected_at}

    def get_rejection_reason(self, obj):
        visit = getattr(obj, "visit", None)
        if visit is not None and visit.rejection_reason:
            return visit.rejection_reason
        return obj.rejection_reason


class VisitSubmitSerializer(serializers.Serializer):
    """Multipart checklist + capture metadata (contracts/api.md). Files are checked in the service."""

    client_visit_id = serializers.UUIDField()
    capture_lat = serializers.FloatField(min_value=-90, max_value=90)
    capture_lng = serializers.FloatField(min_value=-180, max_value=180)
    capture_accuracy_m = serializers.IntegerField(min_value=0)
    captured_at = serializers.DateTimeField()
    is_mocked_location = serializers.BooleanField(required=False, default=False)
    mismatch_explanation = serializers.CharField(
        max_length=500, required=False, allow_blank=True, default=""
    )
    title = serializers.CharField(max_length=120)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    landlord_name = serializers.CharField(max_length=120)
    listing_type = serializers.ChoiceField(choices=Listing.ListingType.choices)
    neighborhood = serializers.SlugRelatedField(slug_field="slug", queryset=Neighborhood.objects.all())
    rent_tsh = serializers.IntegerField(min_value=10_000, max_value=10_000_000)
    advance_months = serializers.IntegerField(min_value=1, max_value=12, required=False, default=6)
    luku_meter = serializers.ChoiceField(choices=Listing.LukuMeter.choices)
    water_source = serializers.ChoiceField(choices=Listing.WaterSource.choices)
    water_tank = serializers.BooleanField(required=False, default=False)
    amenities = serializers.ListField(
        child=serializers.ChoiceField(choices=Listing.Amenity.choices), required=False, default=list
    )
    landmark = serializers.CharField(max_length=160, required=False, allow_blank=True, default="")


class ConsentVerifySerializer(serializers.Serializer):
    code = serializers.CharField(max_length=6, trim_whitespace=True)


class EarningsEntrySerializer(serializers.ModelSerializer):
    """One payout ledger line for the scout's own earnings screen (US5)."""

    listing_title = serializers.CharField(source="listing.title", read_only=True)

    class Meta:
        model = ScoutPayout
        fields = ["id", "listing_title", "amount_tsh", "status", "created_at", "paid_at"]
