"""Staff people views. US2 needs the read-only user list (for the scout select); US7 (T131) adds
the detail, PATCH and POST."""

from django.urls import path

from accounts.models import User

from ..mixins import StaffListView
from ..serializers.people import UserListSerializer


class UserListView(StaffListView):
    serializer_class = UserListSerializer
    queryset = User.objects.all()
    filterset_fields = ["role", "is_staff", "is_active"]
    search_fields = ["phone", "full_name"]
    ordering_fields = ["date_joined", "full_name"]
    ordering = ["full_name", "phone"]


urlpatterns = [
    path("people/users/", UserListView.as_view()),
]
