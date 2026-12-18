"""Staff serializers for people (the list part of T131, used by the scout select in US2)."""

from rest_framework import serializers

from accounts.models import User


class UserListSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "phone", "full_name", "role", "is_staff", "is_active", "date_joined"]
