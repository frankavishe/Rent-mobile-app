import django_filters

from ..mixins import StaffListView
from ..models import StaffAction
from ..serializers.audit import StaffActionSerializer


class AuditFilter(django_filters.FilterSet):
    since = django_filters.IsoDateTimeFilter(field_name="created_at", lookup_expr="gte")
    until = django_filters.IsoDateTimeFilter(field_name="created_at", lookup_expr="lte")

    class Meta:
        model = StaffAction
        fields = ["actor", "action", "object_type", "object_id"]


class AuditListView(StaffListView):
    queryset = StaffAction.objects.select_related("actor")
    serializer_class = StaffActionSerializer
    filterset_class = AuditFilter
    ordering_fields = ["created_at"]
    ordering = ["-created_at", "-id"]
