"""Deposit endpoints (contracts/api.md): the provider callback and the tenant's deposit history."""
import hashlib
import hmac
from importlib import import_module

from django.conf import settings
from rest_framework import generics, serializers, status
from rest_framework.exceptions import APIException, NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .models import Deposit
from .serializers import DepositSerializer


class BadSignature(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "Invalid callback signature."
    default_code = "bad_signature"


class CallbackSerializer(serializers.Serializer):
    request_id = serializers.UUIDField()
    provider_ref = serializers.CharField(required=False, allow_blank=True, default="", max_length=64)
    status = serializers.ChoiceField(choices=["succeeded", "failed"])
    amount_tsh = serializers.IntegerField(required=False, allow_null=True, min_value=0, default=None)
    error = serializers.CharField(required=False, allow_blank=True, default="")


def _valid_signature(request) -> bool:
    given = request.headers.get("X-Dalali-Signature", "")
    expected = hmac.new(
        settings.PAYMENT_CALLBACK_SECRET.encode(), request.body, hashlib.sha256
    ).hexdigest()
    return bool(given) and hmac.compare_digest(given, expected)


# One provider callback URL serves every payment kind. Each module's ``apply_result`` raises its
# own ``UnknownAttempt`` for request ids it doesn't know, and the next module is tried (deposits
# research R2, deals R3, rent R10, add-ons R4). UUID request ids never collide across tables.
PAYMENT_RESULT_HANDLERS = (
    "deposits.services",
    "deals.services",
    "rent.services",
    "bills.services",
    "moving.services",
)


class PaymentCallbackView(APIView):
    """Server-to-server outcome of a collect or refund request (research R2).

    No JWT: the HMAC signature over the raw body is the authentication.
    """

    authentication_classes: list = []
    permission_classes: list = []

    def post(self, request):
        # Read the raw body before DRF parses it so the signature covers the exact bytes.
        if not _valid_signature(request):
            raise BadSignature()
        data = CallbackSerializer(data=request.data)
        if not data.is_valid():
            raise ValidationError(data.errors, code="invalid")
        v = data.validated_data
        for path in PAYMENT_RESULT_HANDLERS:
            handler = import_module(path)
            try:
                result = handler.apply_result(
                    v["request_id"], v["status"] == "succeeded",
                    provider_ref=v["provider_ref"], amount_tsh=v["amount_tsh"], error=v["error"],
                )
            except handler.UnknownAttempt:
                continue
            return Response({"result": result})
        raise NotFound()


def _my_deposits(user):
    return Deposit.objects.filter(tenant=user).select_related(
        "booking", "listing", "listing__neighborhood"
    ).order_by("-created_at", "-id")


class MyDepositListView(generics.ListAPIView):
    """The caller's deposits, newest first, with their rent-credit total."""

    serializer_class = DepositSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return _my_deposits(self.request.user)

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        response.data["credit_total_tsh"] = services.credit_total(request.user)
        return response


class MyDepositDetailView(generics.RetrieveAPIView):
    serializer_class = DepositSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return _my_deposits(self.request.user)
