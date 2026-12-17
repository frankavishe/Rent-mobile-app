"""Tenant-facing deal serializers (contracts/api.md). Whitelisted fields only.

Never: the landlord's phone, caretaker, payout account, any full NIDA number, exact location,
provider references or staff fields. The landlord's name and the address appear only inside the
lease text, which is returned to the deal's own tenant from the offer onwards (spec FR-024).
"""
from django.utils import timezone
from rest_framework import serializers

from deposits.services import mask_phone
from viewings.serializers import ViewingListingSerializer

from . import bank, identity, services
from .lease import lease_url
from .models import Deal, DealPayment, Lease


def _iso(dt):
    return timezone.localtime(dt).isoformat() if dt else None


def _funding(deal):
    """(funded_by, lender_name) from the collect that paid the deal (Phase 7, R7)."""
    collect = (
        deal.payments.filter(direction=DealPayment.Direction.COLLECT, status=DealPayment.Status.SUCCEEDED)
        .order_by("-resolved_at").first()
    )
    if collect is None or deal.paid_at is None:
        return None, ""
    if collect.method == DealPayment.Method.LENDER:
        return "lender", collect.payer_name
    return "tenant", ""


class DealSummarySerializer(serializers.ModelSerializer):
    reference = serializers.CharField(read_only=True)
    listing = ViewingListingSerializer(read_only=True)
    offer_expires_at = serializers.SerializerMethodField()
    funded_by = serializers.SerializerMethodField()
    lender_name = serializers.SerializerMethodField()

    class Meta:
        model = Deal
        fields = [
            "id", "reference", "status", "listing", "total_tsh", "offer_expires_at", "created_at",
            "funded_by", "lender_name",
        ]

    def get_offer_expires_at(self, obj):
        return _iso(obj.offer_expires_at)

    def get_funded_by(self, obj):
        return _funding(obj)[0]

    def get_lender_name(self, obj):
        return _funding(obj)[1]


class DealSerializer(DealSummarySerializer):
    landlord_sign_by = serializers.SerializerMethodField()
    lease = serializers.SerializerMethodField()
    payment = serializers.SerializerMethodField()
    refund = serializers.SerializerMethodField()

    class Meta:
        model = Deal
        fields = [
            "id", "reference", "status", "listing", "move_in_date", "rent_tsh", "advance_months",
            "commission_tsh", "credit_tsh", "total_tsh", "offer_expires_at", "landlord_sign_by",
            "lease", "payment", "refund", "cancel_reason", "created_at", "funded_by", "lender_name",
        ]

    def to_representation(self, obj):
        data = super().to_representation(obj)
        if obj.status == Deal.Status.REQUESTED:
            for key in ("move_in_date", "rent_tsh", "advance_months", "commission_tsh", "total_tsh"):
                data[key] = None
            data["credit_tsh"] = None
        data["cancel_reason"] = obj.cancel_reason or None
        return data

    def get_landlord_sign_by(self, obj):
        return _iso(obj.landlord_sign_by)

    def get_lease(self, obj):
        if obj.status == Deal.Status.REQUESTED:
            return None
        lease = Lease.objects.filter(deal=obj).first()
        if lease is None:
            return None
        return {
            "status": lease.status,
            "body_sw": lease.body_sw,
            "body_en": lease.body_en,
            "url": lease_url(lease),
            "signatures": [
                {
                    "role": sig.role,
                    "verified_name": sig.verified_name,
                    "nida_masked": identity.mask_nida(sig.nida_number),
                    "signed_at": _iso(sig.signed_at),
                }
                for sig in lease.signatures.filter(signed_at__isnull=False).order_by("signed_at")
            ],
        }

    def get_payment(self, obj):
        payment = services.latest_collect(obj)
        if payment is None:
            return None
        return {
            "status": payment.status,
            "method": payment.method,
            "payer_phone_masked": mask_phone(payment.payer_phone) or None,
            # The platform's own account (never the landlord's); base class = no logging on read.
            "bank": bank.BankTransferBackend().instructions(payment)
            if payment.method == DealPayment.Method.BANK else None,
            "amount_tsh": payment.amount_tsh,
        }

    def get_refund(self, obj):
        refund = services.latest_refund(obj)
        # Lender money is returned to the lender; the tenant has no refund to wait for.
        if refund is None or refund.method == DealPayment.Method.LENDER:
            return None
        done = refund.status in (DealPayment.Status.SUCCEEDED, DealPayment.Status.MANUAL)
        return {"status": "refunded" if done else "in_progress", "amount_tsh": refund.amount_tsh}
