from rest_framework import serializers

from .models import User
from .phone import InvalidPhone, normalize_tz_phone


class PhoneField(serializers.CharField):
    def to_internal_value(self, data):
        try:
            return normalize_tz_phone(super().to_internal_value(data))
        except InvalidPhone as exc:
            raise serializers.ValidationError(str(exc), code="invalid_phone") from exc


class OtpRequestSerializer(serializers.Serializer):
    phone = PhoneField()


class OtpVerifySerializer(serializers.Serializer):
    phone = PhoneField()
    code = serializers.RegexField(r"^\s*\d{6}\s*$")


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "phone", "full_name", "role", "preferred_language"]
        read_only_fields = ["id", "phone", "role"]
