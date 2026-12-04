from django.db.models import Count, Q
from rest_framework import generics, viewsets

from .filters import ListingFilter
from .models import Favourite, Listing, Neighborhood
from .serializers import ListingCardSerializer, ListingDetailSerializer, NeighborhoodSerializer


def favourite_ids_for(request):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return set()
    return set(Favourite.objects.filter(user=user).values_list("listing_id", flat=True))


class NeighborhoodListView(generics.ListAPIView):
    serializer_class = NeighborhoodSerializer
    pagination_class = None
    queryset = Neighborhood.objects.annotate(
        verified_listing_count=Count("listings", filter=Q(listings__status=Listing.Status.VERIFIED))
    ).order_by("name")


class ListingViewSet(viewsets.ReadOnlyModelViewSet):
    """Public, verified-only listings (Constitution I)."""

    filterset_class = ListingFilter

    def get_queryset(self):
        return (
            Listing.verified.select_related("neighborhood")
            .prefetch_related("media")
            .order_by("-verified_at", "-id")
        )

    def get_serializer_class(self):
        return ListingDetailSerializer if self.action == "retrieve" else ListingCardSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["favourite_ids"] = favourite_ids_for(self.request)
        return context
