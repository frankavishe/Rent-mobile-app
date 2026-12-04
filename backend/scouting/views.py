from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import generics, status
from rest_framework.exceptions import APIException, NotFound, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.views import InvalidPhoneError

from . import services
from .models import LandlordRequest
from .permissions import IsScout
from .serializers import (
    AssignmentSerializer,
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
