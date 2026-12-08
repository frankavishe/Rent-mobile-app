from rest_framework import serializers

from listings.serializers import ListingCardSerializer


class SignResolutionSerializer(serializers.Serializer):
    """What a sign points at. Never carries landlord, phone or location data (FR-007)."""

    code = serializers.CharField(source="sign.display_code")
    state = serializers.CharField()
    listing_id = serializers.SerializerMethodField()
    suggestions = ListingCardSerializer(many=True)

    def get_listing_id(self, obj):
        return obj["listing"].pk if obj["listing"] is not None else None
