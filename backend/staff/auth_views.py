"""Staff sign-in with phone + OTP (research R3). Only existing active staff get a code; every
valid phone gets the same answer, and no user is ever created here."""

from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework_simplejwt.exceptions import InvalidToken
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts import otp
from accounts.models import OTPCode, User
from accounts.serializers import PhoneField

from .errors import StaffApiError
from .permissions import IsStaff
from .tokens import StaffRefreshToken, StaffTokenRefreshSerializer, active_staff

STAFF_SMS = "Dalali Staff: msimbo wako wa kuingia ni {code}. Your staff sign-in code is {code}."
NEUTRAL_INVALID = "That code is not right."


class StaffUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "phone", "full_name", "role", "is_superuser"]


class _PhoneSerializer(serializers.Serializer):
    phone = PhoneField()


class _VerifySerializer(serializers.Serializer):
    phone = PhoneField()
    code = serializers.RegexField(r"^\s*\d{6}\s*$")


def _phone(data, serializer_class):
    serializer = serializer_class(data=data)
    if not serializer.is_valid():
        if "phone" in serializer.errors:
            raise StaffApiError("Enter a valid Tanzanian mobile number.", "invalid_phone")
        raise StaffApiError(NEUTRAL_INVALID, "invalid_code")
    return serializer.validated_data


def _staff_by_phone(phone):
    user = User.objects.filter(phone=phone).first()
    return user if active_staff(user) else None


class OtpRequestView(APIView):
    authentication_classes: list = []
    permission_classes: list = []

    def post(self, request):
        phone = _phone(request.data, _PhoneSerializer)["phone"]
        if _staff_by_phone(phone) is not None:
            try:
                otp.issue_code(phone, purpose=OTPCode.Purpose.STAFF_LOGIN, message=STAFF_SMS)
            except otp.OtpRateLimited as exc:
                raise StaffApiError(
                    "Please wait before asking for another code.", "otp_rate_limited", 429
                ) from exc
        return Response({"sent": True})


class OtpVerifyView(APIView):
    authentication_classes: list = []
    permission_classes: list = []

    def post(self, request):
        data = _phone(request.data, _VerifySerializer)
        try:
            otp.check_code(data["phone"], data["code"].strip(), OTPCode.Purpose.STAFF_LOGIN)
        except otp.CodeExpired as exc:
            raise StaffApiError("That code has expired. Ask for a new one.", exc.code) from exc
        except otp.TooManyAttempts as exc:
            raise StaffApiError("Too many wrong codes. Ask for a new one.", exc.code) from exc
        except otp.OtpError as exc:
            raise StaffApiError(NEUTRAL_INVALID, "invalid_code") from exc
        user = _staff_by_phone(data["phone"])
        if user is None:
            raise StaffApiError(NEUTRAL_INVALID, "invalid_code")
        refresh = StaffRefreshToken.for_user(user)
        return Response({
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": StaffUserSerializer(user).data,
        })


class StaffTokenRefreshView(APIView):
    authentication_classes: list = []
    permission_classes: list = []

    def post(self, request):
        serializer = StaffTokenRefreshSerializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except (InvalidToken, ValidationError) as exc:
            # No authenticators on this view, so DRF would turn a plain 401 into 403.
            raise StaffApiError(
                "Your session has ended. Sign in again.", "token_not_valid", 401
            ) from exc
        return Response(serializer.validated_data)


class MeView(APIView):
    permission_classes = [IsStaff]

    def get(self, request):
        return Response(StaffUserSerializer(request.user).data)


