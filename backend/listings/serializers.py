"""Tenant-facing serializers. Fields are whitelisted: never add landlord or exact location
(Constitution II, contracts/api.md)."""
from rest_framework import serializers

from .models import Listing, ListingMedia, Neighborhood


def _absolute(request, file_field):
    if not file_field:
        return None
    url = file_field.url
    return request.build_absolute_uri(url) if request else url


class NeighborhoodSerializer(serializers.ModelSerializer):
    lat = serializers.SerializerMethodField()
    lng = serializers.SerializerMethodField()
    verified_listing_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Neighborhood
        fields = ["slug", "name", "ward", "district", "lat", "lng", "verified_listing_count"]

    def get_lat(self, obj):
        return round(obj.center.y, 4)

    def get_lng(self, obj):
        return round(obj.center.x, 4)


class NeighborhoodRefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Neighborhood
        fields = ["slug", "name"]


class ListingCardSerializer(serializers.ModelSerializer):
    neighborhood = NeighborhoodRefSerializer(read_only=True)
    thumbnail_url = serializers.SerializerMethodField()
    has_video = serializers.SerializerMethodField()
    is_favourite = serializers.SerializerMethodField()

    class Meta:
        model = Listing
        fields = [
            "id", "title", "listing_type", "rent_tsh", "advance_months", "neighborhood",
            "landmark", "thumbnail_url", "has_video", "verified_at", "is_favourite",
        ]

    def _media(self, obj):
        # Uses prefetched media (ordered by Meta.ordering) to avoid N+1 queries.
        return list(obj.media.all())

    def get_thumbnail_url(self, obj):
        media = self._media(obj)
        return _absolute(self.context.get("request"), media[0].thumbnail) if media else None

    def get_has_video(self, obj):
        return any(m.kind == ListingMedia.Kind.VIDEO for m in self._media(obj))

    def get_is_favourite(self, obj):
        favourite_ids = self.context.get("favourite_ids")
        return bool(favourite_ids) and obj.id in favourite_ids


class MediaSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()
    thumbnail_url = serializers.SerializerMethodField()

    class Meta:
        model = ListingMedia
        fields = ["id", "kind", "url", "thumbnail_url", "order"]

    def get_url(self, obj):
        return _absolute(self.context.get("request"), obj.file)

    def get_thumbnail_url(self, obj):
        return _absolute(self.context.get("request"), obj.thumbnail)


class ListingDetailSerializer(ListingCardSerializer):
    media = MediaSerializer(many=True, read_only=True)
    approx_lat = serializers.FloatField(read_only=True)
    approx_lng = serializers.FloatField(read_only=True)

    class Meta(ListingCardSerializer.Meta):
        fields = ListingCardSerializer.Meta.fields + [
            "description", "amenities", "luku_meter", "dawasa_water", "water_source", "water_tank",
            "approx_lat", "approx_lng", "media",
        ]


class FavouriteSerializer(serializers.Serializer):
    """A saved listing. Unavailable (no longer verified) listings keep their card but no media."""

    listing = serializers.SerializerMethodField()
    available = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField(read_only=True)

    def get_available(self, obj):
        return obj.listing.status == Listing.Status.VERIFIED

    def get_listing(self, obj):
        return ListingCardSerializer(obj.listing, context=self.context).data
