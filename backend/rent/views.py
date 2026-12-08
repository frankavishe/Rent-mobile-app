"""Tenant rent endpoints (`/me/rent/**`, contracts/api.md). Only the caller's own data; other
tenants' ids are 404."""
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers, status
from rest_framework.exceptions import APIException
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .models import ManagedTenancy, RentMonth, RentPayment
from .serializers import ManagedTenancySerializer, RentMonthSerializer, RentPaymentSerializer

ERROR_STATUS = {
    "invalid_provider": status.HTTP_400_BAD_REQUEST,
    "invalid_phone": status.HTTP_400_BAD_REQUEST,
    "payment_unavailable": status.HTTP_503_SERVICE_UNAVAILABLE,
}


class RentRuleError(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "invalid"


def _call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except services.RentError as exc:
        error = RentRuleError(exc.detail, exc.code)
        error.status_code = ERROR_STATUS.get(exc.code, status.HTTP_409_CONFLICT)
        raise error from exc


def _my_tenancies(user):
    return (
        ManagedTenancy.objects.filter(deal__tenant=user)
        .exclude(status=ManagedTenancy.Status.PENDING)
        .select_related("deal", "deal__listing", "deal__listing__neighborhood")
        .prefetch_related("deal__listing__media")
    )


class MyRentView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ManagedTenancySerializer

    def get_queryset(self):
        return _my_tenancies(self.request.user).order_by("-created_at", "-id")


class MyRentMonthsView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = RentMonthSerializer

    def get_queryset(self):
        tenancy = get_object_or_404(_my_tenancies(self.request.user), pk=self.kwargs["tenancy_id"])
        self.tenancy = tenancy
        return tenancy.months.select_related("tenancy", "tenancy__deal").order_by("-due_date", "-id")

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        tenancy = getattr(self, "tenancy", None)
        if tenancy is not None:
            ctx["oldest"] = {tenancy.pk: services.oldest_open(tenancy)}
        return ctx


class PaySerializer(serializers.Serializer):
    method = serializers.CharField(max_length=10)
    payer_phone = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")


class PayRentMonthView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        month = get_object_or_404(
            RentMonth.objects.select_related("tenancy__deal"),
            pk=pk, tenancy__deal__tenant=request.user,
        )
        if month.tenancy.status == ManagedTenancy.Status.PENDING:
            raise RentRuleError("Rent collection has not started yet.", "management_paused")
        body = PaySerializer(data=request.data)
        body.is_valid(raise_exception=True)
        payment = _call(
            services.start_payment, month, request.user, body.validated_data["method"],
            body.validated_data["payer_phone"],
        )
        return Response(RentPaymentSerializer(payment).data, status=status.HTTP_201_CREATED)


class RentPaymentStatusView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = RentPaymentSerializer

    def get_queryset(self):
        return RentPayment.objects.filter(
            month__tenancy__deal__tenant=self.request.user, direction=RentPayment.Direction.COLLECT,
        ).select_related("month")
