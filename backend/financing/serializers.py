"""Tenant financing shapes (contracts/api.md "Rent-split financing"). Never the commission, the
consent record, NIDA, the lender reference or any landlord/listing field."""
from django.utils import timezone
from rest_framework import serializers

from deals.models import Deal

from .models import FinancingApplication, IncomeBand, IncomeSource

A = FinancingApplication.Status


def _iso(dt):
    return timezone.localtime(dt).isoformat() if dt else None


class ApplicationSerializer(serializers.ModelSerializer):
    plan = serializers.SerializerMethodField()
    created_at = serializers.SerializerMethodField()
    decided_at = serializers.SerializerMethodField()
    funded_at = serializers.SerializerMethodField()
    can_accept = serializers.SerializerMethodField()
    can_withdraw = serializers.SerializerMethodField()

    class Meta:
        model = FinancingApplication
        fields = [
            "id", "status", "lender_name", "amount_tsh", "plan", "decision_reason", "created_at",
            "decided_at", "funded_at", "can_accept", "can_withdraw",
        ]

    def get_plan(self, obj):
        return obj.plan

    def get_created_at(self, obj):
        return _iso(obj.created_at)

    def get_decided_at(self, obj):
        return _iso(obj.decided_at)

    def get_funded_at(self, obj):
        return _iso(obj.funded_at)

    def get_can_accept(self, obj):
        return obj.status == A.APPROVED and obj.deal.status == Deal.Status.TENANT_SIGNED

    def get_can_withdraw(self, obj):
        return obj.is_open


class ApplySerializer(serializers.Serializer):
    income_band = serializers.ChoiceField(choices=IncomeBand.choices)
    income_source = serializers.ChoiceField(choices=IncomeSource.choices)
    employer = serializers.CharField(required=False, allow_blank=True, default="", max_length=120)
    consent = serializers.BooleanField(required=False, default=False)
    consent_version = serializers.CharField(required=False, allow_blank=True, default="", max_length=64)
    language = serializers.ChoiceField(choices=["sw", "en"], required=False, default="sw")


class DecisionSerializer(serializers.Serializer):
    application_ref = serializers.UUIDField()
    decision = serializers.ChoiceField(choices=["approved", "declined"])
    plan = serializers.DictField(required=False, allow_null=True, default=None)
    lender_ref = serializers.CharField(required=False, allow_blank=True, default="", max_length=64)
    reason = serializers.CharField(required=False, allow_blank=True, default="", max_length=300)
