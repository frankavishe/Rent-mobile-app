from rest_framework.permissions import BasePermission

from accounts.models import User


class IsScout(BasePermission):
    """Scout Mode endpoints are for role `scout` only; staff use the admin (FR-008)."""

    message = "Only scouts can use Scout Mode."
    code = "not_scout"

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user and user.is_authenticated and user.is_active and user.role == User.Role.SCOUT
        )
