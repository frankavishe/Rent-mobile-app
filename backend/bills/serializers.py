"""Tenant bill-pay shapes (contracts/api.md "Bill pay"). Never any landlord or listing data."""
from rest_framework import serializers

from deposits.services import mask_phone

from .models import BillPayment, BillPurchase, Kind, SavedAccount

S = BillPurchase.Status

# Tenants see one "processing" while the provider works and one "refund in progress" while the
# refund is pending or being retried by staff.
TENANT_STATUS = {
    S.PAID: "processing",
    S.DELIVERY_FAILED: "processing",
    S.REFUND_PENDING: "refund_in_progress",
    S.REFUND_FAILED: "refund_in_progress",
}


def tenant_status(purchase) -> str:
    return TENANT_STATUS.get(purchase.status, purchase.status)


class BillPurchaseSerializer(serializers.ModelSerializer):
    status = serializers.SerializerMethodField()
    token = serializers.SerializerMethodField()
    units = serializers.SerializerMethodField()
    receipt = serializers.SerializerMethodField()
    provider = serializers.SerializerMethodField()
    payer_phone_masked = serializers.SerializerMethodField()

    class Meta:
        model = BillPurchase
        fields = [
            "id", "kind", "number", "customer_name", "amount_tsh", "fee_tsh", "total_tsh", "status",
            "token", "units", "receipt", "provider", "payer_phone_masked", "created_at",
            "delivered_at", "refunded_at",
        ]

    def _collect(self, obj):
        if not hasattr(obj, "_latest_collect"):
            payments = [p for p in obj.payments.all() if p.direction == BillPayment.Direction.COLLECT]
            obj._latest_collect = max(payments, key=lambda p: (p.created_at, p.pk), default=None)
        return obj._latest_collect

    def get_status(self, obj):
        return tenant_status(obj)

    def _delivered(self, obj, value):
        return value if obj.status == S.DELIVERED else ""

    def get_token(self, obj):
        return self._delivered(obj, obj.token)

    def get_units(self, obj):
        return self._delivered(obj, obj.units)

    def get_receipt(self, obj):
        return self._delivered(obj, obj.receipt)

    def get_provider(self, obj):
        collect = self._collect(obj)
        return collect.method if collect else ""

    def get_payer_phone_masked(self, obj):
        collect = self._collect(obj)
        return mask_phone(collect.payer_phone) if collect else ""


class SavedAccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = SavedAccount
        fields = ["id", "kind", "number", "nickname", "customer_name"]
        read_only_fields = ["kind", "number", "customer_name"]


class LookupSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=Kind.choices)
    number = serializers.CharField(max_length=30)


class CreatePurchaseSerializer(LookupSerializer):
    amount_tsh = serializers.IntegerField()
    provider = serializers.CharField(max_length=10)
    payer_phone = serializers.CharField(max_length=20)


class PaySerializer(serializers.Serializer):
    provider = serializers.CharField(max_length=10)
    payer_phone = serializers.CharField(max_length=20)


class CreateAccountSerializer(LookupSerializer):
    nickname = serializers.CharField(max_length=40)
