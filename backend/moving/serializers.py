"""Tenant moving shapes (contracts/api.md "Moving"). Never commission, mover share, payout data or
any landlord/listing field."""
from django.utils import timezone
from rest_framework import serializers

from deposits.services import mask_phone

from . import services
from .models import MovePayment, MoveRequest

S = MoveRequest.Status
D = MovePayment.Direction
PS = MovePayment.Status


def point_dict(point):
    return {"lat": round(point.y, 6), "lng": round(point.x, 6)}


class PointField(serializers.Field):
    def to_representation(self, value):
        return point_dict(value)

    def to_internal_value(self, data):
        if not isinstance(data, dict):
            raise serializers.ValidationError("Expected {\"lat\": …, \"lng\": …}.")
        return data


class MoveSerializer(serializers.ModelSerializer):
    pickup = PointField()
    destination = PointField()
    window_start = serializers.SerializerMethodField()
    window_end = serializers.SerializerMethodField()
    mover = serializers.SerializerMethodField()
    can_pay = serializers.SerializerMethodField()
    can_cancel = serializers.SerializerMethodField()
    payment = serializers.SerializerMethodField()

    class Meta:
        model = MoveRequest
        fields = [
            "id", "size", "move_date", "window", "window_start", "window_end",
            "pickup", "pickup_note", "destination", "destination_note", "helpers", "tenant_note",
            "status", "price_tsh", "quote_expires_at", "mover", "can_pay", "can_cancel", "cancel_reason",
            "payment", "created_at",
        ]

    def _dt(self, value):
        return serializers.DateTimeField().to_representation(timezone.localtime(value))

    def get_window_start(self, obj):
        return self._dt(obj.window_start)

    def get_window_end(self, obj):
        return self._dt(obj.window_end)

    def get_mover(self, obj):
        if obj.status in (S.BOOKED, S.COMPLETED) and obj.mover is not None:
            return {"name": obj.mover.name, "phone": obj.mover.phone}
        return None

    def get_can_pay(self, obj):
        return obj.status == S.QUOTED and obj.quote_expires_at is not None and timezone.now() < obj.quote_expires_at

    def get_can_cancel(self, obj):
        return services.can_tenant_cancel(obj)

    def get_payment(self, obj):
        payments = list(obj.payments.all())
        collects = [p for p in payments if p.direction == D.COLLECT]
        collect = max(collects, key=lambda p: (p.created_at, p.pk), default=None)
        if collect is None:
            return None
        status = collect.status
        if status == PS.CLOSED:
            status = "failed"
        if collect.status == PS.SUCCEEDED:
            refunds = [p for p in payments if p.direction == D.REFUND]
            if refunds:
                done = any(p.status in (PS.SUCCEEDED, PS.MANUAL) for p in refunds)
                status = "refunded" if done else "refund_in_progress"
        return {
            "id": collect.pk, "status": status, "provider": collect.method,
            "payer_phone_masked": mask_phone(collect.payer_phone),
        }


class CreateMoveSerializer(serializers.Serializer):
    size = serializers.CharField(max_length=10)
    move_date = serializers.DateField()
    window = serializers.CharField(max_length=12)
    pickup = PointField()
    pickup_note = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    destination = PointField()
    destination_note = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    helpers = serializers.IntegerField(required=False, default=0)
    tenant_note = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")


class PaySerializer(serializers.Serializer):
    provider = serializers.CharField(max_length=10)
    payer_phone = serializers.CharField(max_length=20)
