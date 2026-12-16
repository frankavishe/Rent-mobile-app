"""Tenant bill-pay endpoints (`/me/bills/**`, contracts/api.md). Only the caller's own data."""
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import APIException
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .models import BillPurchase, BillSettings, SavedAccount
from .serializers import (
    BillPurchaseSerializer,
    CreateAccountSerializer,
    CreatePurchaseSerializer,
    LookupSerializer,
    PaySerializer,
    SavedAccountSerializer,
)

ERROR_STATUS = {
    "invalid_kind": status.HTTP_400_BAD_REQUEST,
    "invalid_number": status.HTTP_400_BAD_REQUEST,
    "invalid_provider": status.HTTP_400_BAD_REQUEST,
    "invalid_phone": status.HTTP_400_BAD_REQUEST,
    "amount_out_of_range": status.HTTP_400_BAD_REQUEST,
    "nothing_to_pay": status.HTTP_400_BAD_REQUEST,
    "limit_reached": status.HTTP_400_BAD_REQUEST,
    "duplicate": status.HTTP_400_BAD_REQUEST,
    "invalid": status.HTTP_400_BAD_REQUEST,
    "account_not_found": status.HTTP_404_NOT_FOUND,
    "provider_unavailable": status.HTTP_503_SERVICE_UNAVAILABLE,
    "payment_unavailable": status.HTTP_503_SERVICE_UNAVAILABLE,
}


class BillRuleError(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "invalid"


def _call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except services.BillError as exc:
        error = BillRuleError(exc.detail, exc.code)
        error.status_code = ERROR_STATUS.get(exc.code, status.HTTP_409_CONFLICT)
        raise error from exc


def _my_purchases(user):
    return BillPurchase.objects.filter(user=user).prefetch_related("payments")


class BillSettingsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        cfg = BillSettings.current()
        return Response({
            "fee_tsh": cfg.fee_tsh, "luku_min_tsh": cfg.luku_min_tsh,
            "luku_max_tsh": cfg.luku_max_tsh, "dawasa_min_tsh": cfg.dawasa_min_tsh,
        })


class LookupView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        body = LookupSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        kind = body.validated_data["kind"]
        number, found = _call(services.lookup, kind, body.validated_data["number"])
        return Response({
            "kind": kind, "number": number, "customer_name": found.customer_name,
            "outstanding_tsh": found.outstanding_tsh,
        })


class PurchaseListView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = BillPurchaseSerializer

    def get_queryset(self):
        return _my_purchases(self.request.user)

    def create(self, request, *args, **kwargs):
        body = CreatePurchaseSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        v = body.validated_data
        purchase = _call(
            services.create_purchase, request.user, v["kind"], v["number"], v["amount_tsh"],
            v["provider"], v["payer_phone"],
        )
        purchase = _my_purchases(request.user).get(pk=purchase.pk)
        return Response(BillPurchaseSerializer(purchase).data, status=status.HTTP_201_CREATED)


class PurchaseDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = BillPurchaseSerializer

    def get_queryset(self):
        return _my_purchases(self.request.user)


class PurchasePayView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        purchase = get_object_or_404(BillPurchase, pk=pk, user=request.user)
        body = PaySerializer(data=request.data)
        body.is_valid(raise_exception=True)
        _call(
            services.start_payment, purchase, request.user, body.validated_data["provider"],
            body.validated_data["payer_phone"],
        )
        return Response(BillPurchaseSerializer(_my_purchases(request.user).get(pk=pk)).data)


class AccountListView(APIView):
    """Not paginated: at most ``SavedAccount.MAX_PER_USER`` rows."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        accounts = SavedAccount.objects.filter(user=request.user)
        return Response(SavedAccountSerializer(accounts, many=True).data)

    def post(self, request):
        body = CreateAccountSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        v = body.validated_data
        account = _call(services.save_account, request.user, v["kind"], v["number"], v["nickname"])
        return Response(SavedAccountSerializer(account).data, status=status.HTTP_201_CREATED)


class AccountDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = SavedAccountSerializer
    http_method_names = ["get", "patch", "delete"]

    def get_queryset(self):
        return SavedAccount.objects.filter(user=self.request.user)
