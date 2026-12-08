"""Deposit endpoints (contracts/api.md): the provider callback and the tenant's deposit history."""
import hashlib
import hmac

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
        try:
            result = services.apply_result(
                v["request_id"], v["status"] == "succeeded",
                provider_ref=v["provider_ref"], amount_tsh=v["amount_tsh"], error=v["error"],
            )
        except services.UnknownAttempt:
            # Phase 5: deal payments and landlord payouts share this callback (deals research R3).
            from deals import services as deal_services

            try:
                result = deal_services.apply_result(
                    v["request_id"], v["status"] == "succeeded",
                    provider_ref=v["provider_ref"], amount_tsh=v["amount_tsh"], error=v["error"],
                )
            except deal_services.UnknownAttempt:
                # Phase 6: rent payments and rent payouts come last (rent research R10).
                from rent import services as rent_services

                try:
                    result = rent_services.apply_result(
                        v["request_id"], v["status"] == "succeeded",
                        provider_ref=v["provider_ref"], amount_tsh=v["amount_tsh"], error=v["error"],
                    )
                except rent_services.UnknownAttempt as exc:
                    raise NotFound() from exc
        return Response({"result": result})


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
