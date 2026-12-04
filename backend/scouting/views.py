from rest_framework import generics, status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.views import InvalidPhoneError

from . import services
from .models import LandlordRequest
from .serializers import LandlordRequestCreateSerializer, MyRequestSerializer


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
