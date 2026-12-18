"""Staff-scoped JWTs (research R2).

They carry `scope="staff"`, have their own short lifetimes and are the only tokens `IsStaff`
accepts, so a staff member's tenant-app tokens can't reach `/api/v1/staff/**`.
"""

from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework import serializers
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

SCOPE = "staff"


class StaffAccessToken(AccessToken):
    @property
    def lifetime(self):
        return settings.STAFF_ACCESS_TOKEN_LIFETIME


class StaffRefreshToken(RefreshToken):
    access_token_class = StaffAccessToken

    @property
    def lifetime(self):
        return settings.STAFF_REFRESH_TOKEN_LIFETIME

    @classmethod
    def for_user(cls, user):
        token = super().for_user(user)
        token["scope"] = SCOPE
        return token

    @property
    def access_token(self):
        access = super().access_token
        access["scope"] = SCOPE  # copied by simplejwt too; set explicitly to be sure
        return access


def active_staff(user) -> bool:
    return bool(user and user.is_active and user.is_staff)


class StaffTokenRefreshSerializer(serializers.Serializer):
    """Rotate a staff refresh token. Refuses unscoped tokens and users who lost staff access."""

    refresh = serializers.CharField()

    def validate(self, attrs):
        try:
            refresh = StaffRefreshToken(attrs["refresh"])
        except TokenError as exc:
            raise InvalidToken(str(exc)) from exc
        if refresh.get("scope") != SCOPE:
            raise InvalidToken("Not a staff token.")
        user = get_user_model().objects.filter(pk=refresh.get("user_id")).first()
        if not active_staff(user):
            raise InvalidToken("Staff access has been removed.")
        new = StaffRefreshToken.for_user(user)
        return {"access": str(new.access_token), "refresh": str(new)}
