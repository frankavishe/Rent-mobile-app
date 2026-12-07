"""Tenant-facing viewing serializers. Whitelisted fields only: never landlord, caretaker, staff
reason, or exact location (except the owner's booking on its viewing day, research R6)."""
from django.utils import timezone
from rest_framework import serializers

from listings.models import Listing
from listings.serializers import NeighborhoodRefSerializer, _absolute

from . import services
from .models import ViewingBooking


class SlotQuerySerializer(serializers.Serializer):
    # "from" is a Python keyword, so the field is declared under a safe name and remapped.
    to = serializers.DateField(required=False)

    def get_fields(self):
        fields = super().get_fields()
        fields["from"] = serializers.DateField(required=False)
        return fields

    def validate(self, attrs):
        start, end = attrs.get("from"), attrs.get("to")
        if start and end and end < start:
            raise serializers.ValidationError({"to": ["Must not be before 'from'."]})
        return attrs


class BookingCreateSerializer(serializers.Serializer):
    listing = serializers.IntegerField(min_value=1)
    starts_at = serializers.DateTimeField()
    # Phase 4: the deposit is checked in services (invalid_provider / invalid_phone codes).
    provider = serializers.CharField(required=False, allow_blank=True, default="")
    payer_phone = serializers.CharField(required=False, allow_blank=True, default="", max_length=20)


class DepositSummarySerializer(serializers.Serializer):
    """Tenant view of a booking's deposit: no full phone, provider refs or staff fields."""

    id = serializers.IntegerField()
    status = serializers.SerializerMethodField()
    amount_tsh = serializers.IntegerField()
    provider = serializers.CharField()
    payer_phone_masked = serializers.SerializerMethodField()

    def get_status(self, obj):
        from deposits.services import tenant_status

        return tenant_status(obj)

    def get_payer_phone_masked(self, obj):
        from deposits.services import mask_phone

        return mask_phone(obj.payer_phone)


class ViewingListingSerializer(serializers.ModelSerializer):
    neighborhood = NeighborhoodRefSerializer(read_only=True)
    thumbnail_url = serializers.SerializerMethodField()

    class Meta:
        model = Listing
        fields = ["id", "title", "neighborhood", "landmark", "thumbnail_url"]

    def get_thumbnail_url(self, obj):
        media = list(obj.media.all())
        return _absolute(self.context.get("request"), media[0].thumbnail) if media else None


class MyViewingSerializer(serializers.ModelSerializer):
    """Set context ``reveal=True`` only on the detail endpoint of the caller's own booking."""

    listing = ViewingListingSerializer(read_only=True)
    can_cancel = serializers.SerializerMethodField()
    location_revealed = serializers.SerializerMethodField()
    exact_lat = serializers.SerializerMethodField()
    exact_lng = serializers.SerializerMethodField()
    hold_expires_at = serializers.SerializerMethodField()
    deposit = serializers.SerializerMethodField()
    # Phase 5: "Take this room" (deals.services, function-level import keeps viewings independent).
    can_take_room = serializers.SerializerMethodField()
    deal_id = serializers.SerializerMethodField()

    class Meta:
        model = ViewingBooking
        fields = [
            "id", "status", "starts_at", "ends_at", "listing", "can_cancel",
            "location_revealed", "exact_lat", "exact_lng", "hold_expires_at", "deposit",
            "can_take_room", "deal_id", "created_at",
        ]

    def get_can_take_room(self, obj):
        from deals.services import can_take_room

        return can_take_room(obj)

    def get_deal_id(self, obj):
        from deals.services import deal_for_booking

        return deal_for_booking(obj)

    def _now(self):
        return self.context.get("now") or timezone.now()

    def get_can_cancel(self, obj):
        return services.can_cancel(obj, self._now())

    def get_location_revealed(self, obj):
        return bool(self.context.get("reveal")) and services.is_location_revealed(obj, self._now())

    def get_exact_lat(self, obj):
        return round(obj.listing.location.y, 6) if self.get_location_revealed(obj) else None

    def get_hold_expires_at(self, obj):
        if obj.status != ViewingBooking.Status.AWAITING_PAYMENT or not obj.hold_expires_at:
            return None
        return timezone.localtime(obj.hold_expires_at).isoformat()

    def get_deposit(self, obj):
        return DepositSummarySerializer(obj.deposit).data if _has_deposit(obj) else None

    def get_exact_lng(self, obj):
        return round(obj.listing.location.x, 6) if self.get_location_revealed(obj) else None


def _has_deposit(booking):
    from django.core.exceptions import ObjectDoesNotExist

    try:
        booking.deposit
    except ObjectDoesNotExist:
        return False
    return True
