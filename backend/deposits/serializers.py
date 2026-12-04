"""Tenant-facing deposit serializers. Whitelisted fields only: never the full payer phone,
provider references, attempts, staff notes or review flags, and nothing about the landlord."""
from django.utils import timezone
from rest_framework import serializers

from listings.serializers import NeighborhoodRefSerializer

from . import services
from .models import Deposit


class _ViewingRefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    starts_at = serializers.SerializerMethodField()
    status = serializers.CharField()

    def get_starts_at(self, obj):
        return timezone.localtime(obj.starts_at).isoformat()


class _ListingRefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    title = serializers.CharField()
    neighborhood = NeighborhoodRefSerializer()


class DepositSerializer(serializers.ModelSerializer):
    status = serializers.SerializerMethodField()
    payer_phone_masked = serializers.SerializerMethodField()
    viewing = _ViewingRefSerializer(source="booking")
    listing = _ListingRefSerializer()

    class Meta:
        model = Deposit
        fields = [
            "id", "status", "amount_tsh", "provider", "payer_phone_masked", "created_at",
            "settled_at", "viewing", "listing",
        ]

    def get_status(self, obj):
        return services.tenant_status(obj)

    def get_payer_phone_masked(self, obj):
        return services.mask_phone(obj.payer_phone)
