import django_filters
from rest_framework.exceptions import ValidationError

from .models import Listing


class CommaSeparatedFilter(django_filters.CharFilter):
    """`?neighborhood=a,b` -> field__in=[a, b]."""

    def filter(self, qs, value):
        if not value:
            return qs
        values = [v.strip() for v in value.split(",") if v.strip()]
        return qs.filter(**{f"{self.field_name}__in": values})


class ListingFilter(django_filters.FilterSet):
    neighborhood = CommaSeparatedFilter(field_name="neighborhood__slug")
    type = CommaSeparatedFilter(field_name="listing_type")
    min_rent = django_filters.NumberFilter(field_name="rent_tsh", lookup_expr="gte")
    max_rent = django_filters.NumberFilter(field_name="rent_tsh", lookup_expr="lte")

    class Meta:
        model = Listing
        fields = ["neighborhood", "type", "min_rent", "max_rent"]

    def filter_queryset(self, queryset):
        data = self.form.cleaned_data
        lo, hi = data.get("min_rent"), data.get("max_rent")
        if lo is not None and hi is not None and lo > hi:
            raise ValidationError({"min_rent": ["min_rent cannot be greater than max_rent."]})
        return super().filter_queryset(queryset)
