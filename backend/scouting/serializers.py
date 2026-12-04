from rest_framework import serializers

from accounts.serializers import PhoneField
from listings.models import Listing

from .models import LandlordRequest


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
