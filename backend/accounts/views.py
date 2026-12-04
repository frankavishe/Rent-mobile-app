from django.conf import settings
from rest_framework import generics, status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from . import otp
from .serializers import OtpRequestSerializer, OtpVerifySerializer, UserSerializer


class OtpRateLimitedError(APIException):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_detail = "Please wait before requesting another code."
    default_code = "otp_rate_limited"


class OtpVerifyError(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "invalid_code"

    MESSAGES = {
        "invalid_code": "The code is incorrect.",
        "code_expired": "The code has expired. Request a new one.",
        "too_many_attempts": "Too many wrong attempts. Request a new code.",
    }

    def __init__(self, code):
        super().__init__(self.MESSAGES[code], code)


class InvalidPhoneError(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Enter a valid Tanzanian mobile number."
    default_code = "invalid_phone"


def _validated(serializer_class, data):
    serializer = serializer_class(data=data)
    if not serializer.is_valid():
        if "phone" in serializer.errors:
            raise InvalidPhoneError()
        raise ValidationError(serializer.errors)
    return serializer.validated_data


class OtpRequestView(APIView):
    authentication_classes: list = []

    def post(self, request):
        phone = _validated(OtpRequestSerializer, request.data)["phone"]
        try:
            otp.issue_code(phone)
        except otp.OtpRateLimited as exc:
            raise OtpRateLimitedError() from exc
        return Response({
            "phone": phone,
            "expires_in": settings.OTP_TTL_SECONDS,
            "resend_in": settings.OTP_RESEND_SECONDS,
        })


class OtpVerifyView(APIView):
    authentication_classes: list = []

    def post(self, request):
        data = _validated(OtpVerifySerializer, request.data)
        try:
            user, created = otp.verify_code(data["phone"], data["code"].strip())
        except otp.OtpError as exc:
            raise OtpVerifyError(exc.code) from exc
        refresh = RefreshToken.for_user(user)
        return Response({
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": UserSerializer(user).data,
            "created": created,
        })


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user
