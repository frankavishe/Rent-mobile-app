"""Tenant deal endpoints (contracts/api.md) and the public read-only lease page."""
from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from rest_framework import generics, serializers, status
from rest_framework.exceptions import APIException
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts import otp
from viewings.models import ViewingBooking

from . import identity, services
from .models import Deal, Lease
from .serializers import DealSerializer, DealSummarySerializer

# HTTP status per service error code; anything unlisted is 409 (contracts/api.md).
ERROR_STATUS = {
    "not_attended": status.HTTP_400_BAD_REQUEST,
    "invalid_provider": status.HTTP_400_BAD_REQUEST,
    "invalid_phone": status.HTTP_400_BAD_REQUEST,
    "invalid_nida": status.HTTP_400_BAD_REQUEST,
    "name_required": status.HTTP_400_BAD_REQUEST,
    "nida_not_found": status.HTTP_404_NOT_FOUND,
    "identity_unavailable": status.HTTP_503_SERVICE_UNAVAILABLE,
    "payment_unavailable": status.HTTP_503_SERVICE_UNAVAILABLE,
    "invalid_code": status.HTTP_400_BAD_REQUEST,
    "code_expired": status.HTTP_400_BAD_REQUEST,
    "too_many_attempts": status.HTTP_429_TOO_MANY_REQUESTS,
    "otp_rate_limited": status.HTTP_429_TOO_MANY_REQUESTS,
}

OTP_DETAIL = {
    "invalid_code": "That code is not right.",
    "code_expired": "That code has expired. Ask for a new one.",
    "too_many_attempts": "Too many wrong codes. Ask for a new one later.",
    "otp_rate_limited": "Please wait before asking for another code.",
}


class DealRuleError(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "invalid"


def _raise(code, detail, exc):
    error = DealRuleError(detail, code)
    error.status_code = ERROR_STATUS.get(code, status.HTTP_409_CONFLICT)
    raise error from exc


def _call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except services.DealError as exc:
        _raise(exc.code, exc.detail, exc)
    except otp.OtpError as exc:
        _raise(exc.code, OTP_DETAIL.get(exc.code, "Code error."), exc)


def _my_deals(user):
    return Deal.objects.filter(tenant=user).select_related(
        "listing", "listing__neighborhood"
    ).prefetch_related("listing__media").order_by("-created_at", "-id")


class DealCreateSerializer(serializers.Serializer):
    booking = serializers.IntegerField(min_value=1)


class SignStartSerializer(serializers.Serializer):
    nida_number = serializers.CharField(max_length=40)


class SignSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=10)


class PaySerializer(serializers.Serializer):
    method = serializers.CharField(required=False, allow_blank=True, default="")
    payer_phone = serializers.CharField(required=False, allow_blank=True, default="", max_length=20)


class MyDealListView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = DealSummarySerializer

    def get_queryset(self):
        return _my_deals(self.request.user)

    def create(self, request, *args, **kwargs):
        data = DealCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        booking = ViewingBooking.objects.select_related("listing").filter(
            pk=data.validated_data["booking"]
        ).first()
        if booking is None:
            _raise("not_attended", services.NotAttended.default_detail, None)
        deal = _call(services.request_deal, request.user, booking)
        deal = _my_deals(request.user).get(pk=deal.pk)
        return Response(DealSerializer(deal, context={"request": request}).data, status=status.HTTP_201_CREATED)


class MyDealDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = DealSerializer

    def get_queryset(self):
        return _my_deals(self.request.user)


class _DealAction(APIView):
    permission_classes = [IsAuthenticated]

    def deal(self, request, pk):
        return get_object_or_404(_my_deals(request.user), pk=pk)

    def respond(self, request, pk, code=status.HTTP_200_OK):
        deal = _my_deals(request.user).get(pk=pk)
        return Response(DealSerializer(deal, context={"request": request}).data, status=code)


class SignStartView(_DealAction):
    def post(self, request, pk):
        deal = self.deal(request, pk)
        data = SignStartSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        signature = _call(services.start_tenant_signing, deal, data.validated_data["nida_number"])
        return Response({"verified_name": signature.verified_name, "code_sent": True})


class SignView(_DealAction):
    def post(self, request, pk):
        deal = self.deal(request, pk)
        data = SignSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        _call(services.tenant_sign, deal, data.validated_data["code"])
        return self.respond(request, pk)


class PayView(_DealAction):
    def post(self, request, pk):
        deal = self.deal(request, pk)
        data = PaySerializer(data=request.data)
        data.is_valid(raise_exception=True)
        _call(services.start_payment, deal, data.validated_data["method"], data.validated_data["payer_phone"])
        return self.respond(request, pk, status.HTTP_202_ACCEPTED)


STATUS_LABEL = {
    Lease.Status.DRAFT: ("Rasimu", "Draft"),
    Lease.Status.TENANT_SIGNED: ("Imesainiwa na mpangaji", "Signed by the tenant"),
    Lease.Status.SIGNED: ("Imesainiwa na pande zote", "Signed by both parties"),
    Lease.Status.VOID: ("Imebatilishwa", "Void"),
}


def lease_page(request, token):
    """Read-only lease (research R7). The unguessable token is the key; no phones or full NIDA."""
    lease = Lease.objects.select_related("deal").filter(share_token=token).first()
    if lease is None:
        raise Http404()
    signatures = [
        {
            "role": sig.get_role_display(),
            "name": sig.verified_name,
            "nida": identity.mask_nida(sig.nida_number),
            "signed_at": timezone.localtime(sig.signed_at),
        }
        for sig in lease.signatures.filter(signed_at__isnull=False).order_by("signed_at")
    ]
    sw, en = STATUS_LABEL[lease.status]
    return render(request, "deals/lease_page.html", {
        "lease": lease, "reference": lease.deal.reference, "status_sw": sw, "status_en": en,
        "signatures": signatures, "void": lease.status == Lease.Status.VOID,
    })
