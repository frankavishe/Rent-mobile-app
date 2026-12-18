"""Staff serializers for listings, landlords, neighbourhoods and media (T043).

Unlike the tenant serializers, these carry the landlord and the exact location: they are only
reachable behind `IsStaff`.
"""

from pathlib import Path

from django.contrib.gis.geos import Point
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from accounts.phone import InvalidPhone, normalize_tz_phone
from deals.models import LandlordPayoutAccount
from listings.models import Favourite, Landlord, Listing, ListingMedia, Neighborhood
from signs.models import GateSign
from viewings.models import BlockedDate, VisitingWindow

PHOTO_TYPES = {".jpg", ".jpeg", ".png", ".webp"}
PHOTO_MAX_BYTES = 10 * 1024 * 1024  # the model's limit (ListingMedia.clean)
VIDEO_MAX_BYTES = 200 * 1024 * 1024


class LatLngField(serializers.Field):
    """`{lat, lng}` (6 decimals) ⇄ `Point(lng, lat, srid=4326)`."""

    default_error_messages = {"invalid_location": "Enter a valid latitude and longitude."}

    def to_representation(self, value):
        if value is None:
            return None
        return {"lat": round(value.y, 6), "lng": round(value.x, 6)}

    def to_internal_value(self, data):
        try:
            lat, lng = float(data["lat"]), float(data["lng"])
        except (TypeError, KeyError, ValueError):
            self.fail("invalid_location")
        if not (-90 <= lat <= 90 and -180 <= lng <= 180):
            self.fail("invalid_location")
        return Point(round(lng, 6), round(lat, 6), srid=4326)


class TzPhoneField(serializers.CharField):
    def to_internal_value(self, data):
        value = super().to_internal_value(data)
        if value == "" and self.allow_blank:
            return ""
        try:
            return normalize_tz_phone(value)
        except InvalidPhone as exc:
            raise serializers.ValidationError(str(exc), code="invalid_phone") from exc


def full_clean_or_400(instance, exclude=None):
    try:
        instance.full_clean(exclude=exclude)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(
            exc.message_dict if hasattr(exc, "error_dict") else {"non_field_errors": exc.messages}
        ) from exc


class NeighbourhoodSerializer(serializers.ModelSerializer):
    center = LatLngField()
    listing_count = serializers.IntegerField(read_only=True, required=False)

    class Meta:
        model = Neighborhood
        fields = ["id", "name", "slug", "ward", "district", "center", "listing_count"]


class PayoutAccountSerializer(serializers.ModelSerializer):
    masked = serializers.CharField(read_only=True)

    class Meta:
        model = LandlordPayoutAccount
        fields = [
            "kind", "wallet_provider", "wallet_phone", "bank_name", "account_name",
            "account_number", "masked", "updated_at",
        ]
        read_only_fields = ["updated_at"]

    def validate(self, attrs):
        landlord = self.context["landlord"]
        instance = self.instance or LandlordPayoutAccount(landlord=landlord)
        for key, value in attrs.items():
            setattr(instance, key, value)
        if instance.kind == LandlordPayoutAccount.Kind.WALLET:
            instance.bank_name = instance.account_name = instance.account_number = ""
        else:
            instance.wallet_provider = instance.wallet_phone = ""
        full_clean_or_400(instance, exclude=["landlord", "updated_by"])
        return {
            f: getattr(instance, f)
            for f in ("kind", "wallet_provider", "wallet_phone", "bank_name", "account_name",
                      "account_number")
        }


class LandlordSerializer(serializers.ModelSerializer):
    phone = TzPhoneField()
    caretaker_phone = TzPhoneField(required=False, allow_blank=True)
    payout_account = serializers.SerializerMethodField()
    listing_count = serializers.IntegerField(read_only=True, required=False)

    class Meta:
        model = Landlord
        fields = [
            "id", "full_name", "phone", "channel", "language", "caretaker_name",
            "caretaker_phone", "caretaker_channel", "caretaker_language", "notes",
            "payout_account", "listing_count", "created_at",
        ]
        read_only_fields = ["created_at"]

    def get_payout_account(self, obj):
        account = getattr(obj, "payout_account", None)
        try:
            return PayoutAccountSerializer(account).data if account is not None else None
        except LandlordPayoutAccount.DoesNotExist:  # pragma: no cover
            return None


class LandlordBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Landlord
        fields = ["id", "full_name", "phone", "caretaker_phone"]


def _has_scout_visit(listing) -> bool:
    try:
        return listing.scout_visit is not None
    except Exception:  # noqa: BLE001 - RelatedObjectDoesNotExist
        return False


class ListingListSerializer(serializers.ModelSerializer):
    neighbourhood = serializers.CharField(source="neighborhood.name", read_only=True)
    landlord_name = serializers.CharField(source="landlord.full_name", read_only=True)
    media_count = serializers.IntegerField(read_only=True)
    not_as_advertised_count = serializers.IntegerField(read_only=True)
    source = serializers.SerializerMethodField()
    thumbnail = serializers.SerializerMethodField()

    class Meta:
        model = Listing
        fields = [
            "id", "title", "listing_type", "rent_tsh", "status", "neighbourhood",
            "landlord_name", "media_count", "not_as_advertised_count", "source", "thumbnail",
            "created_at", "verified_at",
        ]

    def get_source(self, obj):
        return "scout" if _has_scout_visit(obj) else "staff"

    def get_thumbnail(self, obj):
        first = next(iter(obj.media.all()), None)
        if first is None or not first.thumbnail:
            return None
        return _abs(self.context.get("request"), first.thumbnail.url)


def _abs(request, url):
    """Relative media URLs: the staff web serves /media/** from the API through a rewrite, so an
    absolute URL built from the BFF's internal host (api:8000) would be unreachable."""
    return url


class MediaSerializer(serializers.ModelSerializer):
    file_url = serializers.SerializerMethodField()
    thumbnail_url = serializers.SerializerMethodField()

    class Meta:
        model = ListingMedia
        fields = ["id", "kind", "order", "file_url", "thumbnail_url"]

    def get_file_url(self, obj):
        return _abs(self.context.get("request"), obj.file.url) if obj.file else None

    def get_thumbnail_url(self, obj):
        return _abs(self.context.get("request"), obj.thumbnail.url) if obj.thumbnail else None


class MediaUploadSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=ListingMedia.Kind.choices)
    file = serializers.FileField()
    thumbnail = serializers.ImageField(required=False)
    order = serializers.IntegerField(required=False, min_value=0, max_value=32767)

    def validate(self, attrs):
        upload = attrs["file"]
        ext = Path(upload.name or "").suffix.lower()
        if attrs["kind"] == ListingMedia.Kind.PHOTO:
            if ext not in PHOTO_TYPES:
                raise serializers.ValidationError({"file": "Photos must be JPEG, PNG or WebP."})
            if upload.size > PHOTO_MAX_BYTES:
                raise serializers.ValidationError({"file": "Photos must be 10 MB or smaller."})
        else:
            if ext != ".mp4":
                raise serializers.ValidationError({"file": "Videos must be MP4."})
            if upload.size > VIDEO_MAX_BYTES:
                raise serializers.ValidationError({"file": "Videos must be 200 MB or smaller."})
            if not attrs.get("thumbnail"):
                raise serializers.ValidationError(
                    {"thumbnail": "Upload a poster image for the video."}
                )
        return attrs


class MediaOrderSerializer(serializers.Serializer):
    order = serializers.IntegerField(min_value=0, max_value=32767)


class WindowSerializer(serializers.ModelSerializer):
    class Meta:
        model = VisitingWindow
        fields = ["id", "weekday", "start_time", "end_time"]
        read_only_fields = ["id"]


class WindowsPutSerializer(serializers.Serializer):
    windows = WindowSerializer(many=True)


class BlockedDateSerializer(serializers.ModelSerializer):
    class Meta:
        model = BlockedDate
        fields = ["id", "date", "note"]
        read_only_fields = ["id"]
        extra_kwargs = {"note": {"required": False, "allow_blank": True}}


class BlockedDatesPutSerializer(serializers.Serializer):
    dates = BlockedDateSerializer(many=True)

    def validate_dates(self, value):
        seen, unique = set(), []
        for item in value:
            if item["date"] not in seen:
                seen.add(item["date"])
                unique.append(item)
        return unique


class SignBriefSerializer(serializers.ModelSerializer):
    display_code = serializers.CharField(read_only=True)
    link = serializers.CharField(read_only=True)

    class Meta:
        model = GateSign
        fields = ["id", "code", "display_code", "link", "status", "scan_count", "last_scan_at",
                  "created_at"]


def _user_brief(user):
    if user is None:
        return None
    return {"id": user.pk, "full_name": user.full_name or f"User #{user.pk}"}


def listing_allowed_actions(listing) -> list[str]:
    """Mirrors what the admin actions accept; scouted listings are verified from the visit."""
    actions = []
    if listing.status != Listing.Status.VERIFIED and not _has_scout_visit(listing):
        actions.append("mark_verified")
    if listing.status != Listing.Status.RENTED:
        actions.append("mark_rented")
    if listing.status != Listing.Status.DRAFT:
        actions.append("unpublish")
    if listing.status == Listing.Status.VERIFIED and not listing.signs.filter(
        status=GateSign.Status.ACTIVE
    ).exists():
        actions.append("create_sign")
    return actions


class ListingDetailSerializer(serializers.ModelSerializer):
    location = LatLngField()
    neighbourhood = serializers.PrimaryKeyRelatedField(source="neighborhood", read_only=True)
    neighbourhood_name = serializers.CharField(source="neighborhood.name", read_only=True)
    landlord = LandlordBriefSerializer(read_only=True)
    media = MediaSerializer(many=True, read_only=True)
    windows = WindowSerializer(source="visiting_windows", many=True, read_only=True)
    blocked_dates = BlockedDateSerializer(many=True, read_only=True)
    signs = SignBriefSerializer(many=True, read_only=True)
    verified_by = serializers.SerializerMethodField()
    verified_scout = serializers.SerializerMethodField()
    media_count = serializers.SerializerMethodField()
    not_as_advertised_count = serializers.SerializerMethodField()
    source = serializers.SerializerMethodField()
    allowed_actions = serializers.SerializerMethodField()

    class Meta:
        model = Listing
        fields = [
            "id", "title", "description", "listing_type", "rent_tsh", "advance_months",
            "neighbourhood", "neighbourhood_name", "landlord", "location", "landmark",
            "amenities", "luku_meter", "water_source", "water_tank", "status", "verified_by",
            "verified_at", "verified_scout", "media", "windows", "blocked_dates", "signs",
            "media_count", "not_as_advertised_count", "source", "allowed_actions",
            "created_at", "updated_at",
        ]

    def get_verified_by(self, obj):
        return _user_brief(obj.verified_by)

    def get_verified_scout(self, obj):
        return _user_brief(obj.verified_scout)

    def get_media_count(self, obj):
        return obj.media.count()

    def get_not_as_advertised_count(self, obj):
        return obj.deposits.filter(not_as_advertised=True).count()

    def get_source(self, obj):
        return "scout" if _has_scout_visit(obj) else "staff"

    def get_allowed_actions(self, obj):
        return listing_allowed_actions(obj)


class ListingWriteSerializer(serializers.ModelSerializer):
    location = LatLngField()
    neighbourhood = serializers.PrimaryKeyRelatedField(
        source="neighborhood", queryset=Neighborhood.objects.all()
    )
    landlord = serializers.PrimaryKeyRelatedField(queryset=Landlord.objects.all())
    amenities = serializers.ListField(
        child=serializers.ChoiceField(choices=Listing.Amenity.choices), required=False
    )

    class Meta:
        model = Listing
        fields = [
            "title", "description", "listing_type", "rent_tsh", "advance_months", "neighbourhood",
            "landlord", "location", "landmark", "amenities", "luku_meter", "water_source",
            "water_tank",
        ]

    def validate_rent_tsh(self, value):
        if isinstance(self.initial_data.get("rent_tsh"), float) and not float(
            self.initial_data["rent_tsh"]
        ).is_integer():
            raise serializers.ValidationError("Rent must be a whole number of TSh.", code="invalid_amount")
        return value


class FavouriteSerializer(serializers.ModelSerializer):
    user = serializers.SerializerMethodField()
    listing_title = serializers.CharField(source="listing.title", read_only=True)

    class Meta:
        model = Favourite
        fields = ["id", "user", "listing", "listing_title", "created_at"]

    def get_user(self, obj):
        return {"id": obj.user_id, "full_name": obj.user.full_name, "phone": obj.user.phone}
