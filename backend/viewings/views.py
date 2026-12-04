from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.exceptions import APIException, NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from deposits.models import DepositSettings
from listings.models import Listing

from . import services
from .models import ViewingBooking, ViewingSettings
from .serializers import BookingCreateSerializer, MyViewingSerializer, SlotQuerySerializer

# HTTP status per service error code (contracts/api.md).
ERROR_STATUS = {
    "name_required": status.HTTP_400_BAD_REQUEST,
    "slot_unavailable": status.HTTP_400_BAD_REQUEST,
    "invalid_provider": status.HTTP_400_BAD_REQUEST,
    "invalid_phone": status.HTTP_400_BAD_REQUEST,
    "payment_unavailable": status.HTTP_503_SERVICE_UNAVAILABLE,
}


class BookingRuleError(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "invalid"


def _raise(exc: services.BookingError):
    error = BookingRuleError(exc.detail, exc.code)
    error.status_code = ERROR_STATUS.get(exc.code, status.HTTP_409_CONFLICT)
    raise error from exc


def _iso(dt):
    return timezone.localtime(dt).isoformat()


class ViewingSlotsView(APIView):
    """Free slots of a verified listing (public)."""

    def get(self, request, pk):
        listing = get_object_or_404(Listing.verified, pk=pk)
        query = SlotQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        days = services.free_slots(listing, query.validated_data.get("from"), query.validated_data.get("to"))
        return Response({
            "slot_minutes": ViewingSettings.current().slot_minutes,
            "deposit_amount_tsh": DepositSettings.current().amount_tsh,
            "days": [
                {
                    "date": day.isoformat(),
                    "slots": [{"starts_at": _iso(s), "ends_at": _iso(e)} for s, e in slots],
                }
                for day, slots in days
            ],
        })


def _my_bookings(user):
    return ViewingBooking.objects.filter(tenant=user).select_related(
        "listing", "listing__neighborhood", "deposit"
    ).prefetch_related("listing__media")


class BookingCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = BookingCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        listing = Listing.verified.filter(pk=data.validated_data["listing"]).first()
        if listing is None:
            raise NotFound()
        try:
            booking = services.create_booking(
                request.user, listing, data.validated_data["starts_at"],
                data.validated_data["provider"], data.validated_data["payer_phone"],
            )
        except services.BookingError as exc:
            _raise(exc)
        except Listing.DoesNotExist as exc:
            raise NotFound() from exc
        booking = _my_bookings(request.user).get(pk=booking.pk)
        return Response(
            MyViewingSerializer(booking, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class MyViewingListView(generics.ListAPIView):
    serializer_class = MyViewingSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        now = timezone.now()
        qs = _my_bookings(self.request.user)
        upcoming = qs.filter(services.live_q(now), starts_at__gte=now)
        if self.request.query_params.get("scope") == "past":
            return qs.exclude(pk__in=upcoming.values("pk")).order_by("-starts_at", "-id")
        return upcoming.order_by("starts_at", "id")


class MyViewingDetailView(generics.RetrieveAPIView):
    serializer_class = MyViewingSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return _my_bookings(self.request.user)

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "reveal": True}


class MyViewingCancelView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        booking = get_object_or_404(_my_bookings(request.user), pk=pk)
        try:
            services.cancel_by_tenant(booking)
        except services.BookingError as exc:
            _raise(exc)
        booking = _my_bookings(request.user).get(pk=pk)
        return Response(MyViewingSerializer(booking, context={"request": request, "reveal": True}).data)
