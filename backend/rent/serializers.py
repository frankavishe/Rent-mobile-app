"""Tenant rent serializers. The fee %, landlord share, payout details and landlord phones never
appear here: they are between the landlord and the platform (contracts/api.md)."""
from django.utils import timezone
from rest_framework import serializers

from deals import bank
from deposits.services import mask_phone
from viewings.serializers import ViewingListingSerializer

from . import services
from .models import ManagedTenancy, RentMonth, RentPayment


def _iso(value):
    return timezone.localtime(value).isoformat() if value else None


class RentMonthSerializer(serializers.ModelSerializer):
    display_status = serializers.SerializerMethodField()
    paid_at = serializers.SerializerMethodField()
    days_left = serializers.SerializerMethodField()
    days_late = serializers.SerializerMethodField()
    payable = serializers.SerializerMethodField()

    class Meta:
        model = RentMonth
        fields = [
            "id", "due_date", "amount_tsh", "status", "display_status", "paid_at", "method",
            "days_left", "days_late", "payable",
        ]

    def _today(self):
        return self.context.get("today") or timezone.localdate()

    def get_display_status(self, obj):
        return obj.display_status(self._today())

    def get_paid_at(self, obj):
        return _iso(obj.paid_at)

    def get_days_left(self, obj):
        return max(0, (obj.due_date - self._today()).days) if obj.status == RentMonth.Status.OPEN else 0

    def get_days_late(self, obj):
        return obj.days_late(self._today()) if obj.status == RentMonth.Status.OPEN else 0

    def get_payable(self, obj):
        tenancy = obj.tenancy
        oldest = self.context.get("oldest", {}).get(tenancy.pk, services.oldest_open(tenancy))
        return services.payability(obj, tenancy, oldest) is None


class ManagedTenancySerializer(serializers.ModelSerializer):
    deal_id = serializers.IntegerField(source="deal.pk")
    deal_reference = serializers.CharField(source="deal.reference")
    listing = ViewingListingSerializer(source="deal.listing")
    next_month = serializers.SerializerMethodField()
    ended_at = serializers.SerializerMethodField()

    class Meta:
        model = ManagedTenancy
        fields = ["id", "deal_id", "deal_reference", "listing", "status", "rent_tsh", "next_month", "ended_at"]

    def get_next_month(self, obj):
        month = services.oldest_open(obj)
        if month is None:
            return None
        ctx = {**self.context, "oldest": {obj.pk: month}}
        return RentMonthSerializer(month, context=ctx).data

    def get_ended_at(self, obj):
        return _iso(obj.ended_at)


class RentPaymentSerializer(serializers.ModelSerializer):
    month_id = serializers.IntegerField()
    month_status = serializers.CharField(source="month.status")
    payer_phone_masked = serializers.SerializerMethodField()
    bank = serializers.SerializerMethodField()
    created_at = serializers.SerializerMethodField()

    class Meta:
        model = RentPayment
        fields = [
            "id", "month_id", "status", "month_status", "method", "amount_tsh", "payer_phone_masked",
            "bank", "created_at",
        ]

    def get_payer_phone_masked(self, obj):
        return mask_phone(obj.payer_phone) or None

    def get_bank(self, obj):
        # The platform's own account (never the landlord's); the base class does no logging on read.
        if obj.method != RentPayment.Method.BANK:
            return None
        return bank.BankTransferBackend().instructions(obj)

    def get_created_at(self, obj):
        return _iso(obj.created_at)
