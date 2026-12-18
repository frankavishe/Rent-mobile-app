from rest_framework.exceptions import NotAuthenticated, PermissionDenied
from rest_framework.permissions import BasePermission

from .tokens import SCOPE, active_staff


class NotStaff(PermissionDenied):
    default_detail = "Staff access is required."
    default_code = "not_staff"


class IsStaff(BasePermission):
    """A staff-scoped token *and* an active `is_staff` user, read from the DB on each request."""

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated or request.auth is None:
            raise NotAuthenticated()
        try:
            scope = request.auth.get("scope")
        except AttributeError:
            scope = None
        if scope != SCOPE or not active_staff(user):
            raise NotStaff()
        return True
