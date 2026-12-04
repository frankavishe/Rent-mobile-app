from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import generics, status
from rest_framework.exceptions import APIException, NotFound, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts import otp
from accounts.views import InvalidPhoneError, OtpRateLimitedError, OtpVerifyError

from . import services
from .models import LandlordRequest, ScoutPayout
from .permissions import IsScout
from .serializers import (
    AssignmentSerializer,
    ConsentVerifySerializer,
    EarningsEntrySerializer,
    LandlordRequestCreateSerializer,
    MyRequestSerializer,
    VisitSubmitSerializer,
)


class RequestRateLimitedError(APIException):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_detail = "You have sent too many requests today. Try again tomorrow."
    default_code = "request_rate_limited"


class LandlordRequestCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = LandlordRequestCreateSerializer(data=request.data)
        if not serializer.is_valid():
            if "contact_phone" in serializer.errors:
                raise InvalidPhoneError()
            raise ValidationError(serializer.errors)
        try:
            landlord_request = services.create_request(request.user, **serializer.validated_data)
        except services.RequestRateLimited as exc:
            raise RequestRateLimitedError() from exc
        return Response(MyRequestSerializer(landlord_request).data, status=status.HTTP_201_CREATED)


class MyLandlordRequestListView(generics.ListAPIView):
    serializer_class = MyRequestSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return LandlordRequest.objects.filter(requester=self.request.user).order_by("-created_at", "-id")


# --- Scout Mode (US2) ---


class RequestClosedError(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "This request has been closed and accepts no more visits."
    default_code = "request_closed"


class AlreadyApprovedError(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "This visit has already been approved."
    default_code = "already_approved"


class VisitRuleError(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "invalid"


def _scout_requests(user):
    return (
        LandlordRequest.objects.filter(assigned_scout=user, closed=False)
        .select_related("consent", "visit")
        .order_by("-assigned_at", "-id")
    )


class AssignmentListView(generics.ListAPIView):
    serializer_class = AssignmentSerializer
    permission_classes = [IsScout]

    def get_queryset(self):
        return _scout_requests(self.request.user)


class AssignmentDetailView(generics.RetrieveAPIView):
    serializer_class = AssignmentSerializer
    permission_classes = [IsScout]

    def get_queryset(self):
        return _scout_requests(self.request.user)


class VisitSubmitView(APIView):
    permission_classes = [IsScout]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, pk):
        serializer = VisitSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            visit, created = services.submit_visit(
                request.user,
                pk,
                serializer.validated_data,
                videos=request.FILES.getlist("video"),
                posters=request.FILES.getlist("video_poster"),
                photos=request.FILES.getlist("photo"),
                consent_slip=request.FILES.get("consent_slip"),
            )
        except services.NotAssigned as exc:
            raise NotFound() from exc
        except services.RequestClosed as exc:
            raise RequestClosedError() from exc
        except services.AlreadyApproved as exc:
            raise AlreadyApprovedError() from exc
        except services.VisitRejected as exc:
            if exc.field:
                raise ValidationError({exc.field: [exc.detail]}) from exc
            raise VisitRuleError(exc.detail, exc.code) from exc
        except DjangoValidationError as exc:
            raise ValidationError(getattr(exc, "message_dict", {"media": exc.messages})) from exc
        return Response(
            services.visit_result(visit),
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


# --- Landlord consent by SMS code (US3) ---


class ConsentRecordedError(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Consent for this request is already recorded."
    default_code = "consent_recorded"


def _consent_body(consent):
    return {"method": consent.method, "collected_at": consent.collected_at}


class ConsentSmsSendView(APIView):
    permission_classes = [IsScout]

    def post(self, request, pk):
        try:
            phone = services.send_consent_code(request.user, pk)
        except services.NotAssigned as exc:
            raise NotFound() from exc
        except services.RequestClosed as exc:
            raise RequestClosedError() from exc
        except services.ConsentAlreadyRecorded as exc:
            raise ConsentRecordedError() from exc
        except otp.OtpRateLimited as exc:
            raise OtpRateLimitedError() from exc
        return Response({
            "phone": phone,
            "expires_in": settings.OTP_TTL_SECONDS,
            "resend_in": settings.OTP_RESEND_SECONDS,
        })


class ConsentSmsVerifyView(APIView):
    permission_classes = [IsScout]

    def post(self, request, pk):
        serializer = ConsentVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            consent = services.verify_consent_code(request.user, pk, serializer.validated_data["code"])
        except services.NotAssigned as exc:
            raise NotFound() from exc
        except services.RequestClosed as exc:
            raise RequestClosedError() from exc
        except otp.OtpError as exc:
            raise OtpVerifyError(exc.code) from exc
        return Response(_consent_body(consent))


# --- Scout earnings (US5) ---


class EarningsView(generics.ListAPIView):
    """My payout entries, paginated, with totals over all of them (contracts/api.md)."""

    serializer_class = EarningsEntrySerializer
    permission_classes = [IsScout]

    def get_queryset(self):
        return (
            ScoutPayout.objects.filter(scout=self.request.user)
            .select_related("listing")
            .order_by("-created_at", "-id")
        )

    def list(self, request, *args, **kwargs):
        from django.db.models import Q, Sum, Value
        from django.db.models.functions import Coalesce

        response = super().list(request, *args, **kwargs)
        totals = self.get_queryset().aggregate(
            pending=Coalesce(Sum("amount_tsh", filter=Q(status=ScoutPayout.Status.PENDING)), Value(0)),
            paid=Coalesce(Sum("amount_tsh", filter=Q(status=ScoutPayout.Status.PAID)), Value(0)),
        )
        response.data = {
            "pending_total_tsh": totals["pending"],
            "paid_total_tsh": totals["paid"],
            **response.data,
        }
        return response
