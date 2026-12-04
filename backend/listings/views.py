from django.db.models import Count, Prefetch, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .filters import ListingFilter
from .models import Favourite, Listing, ListingMedia, Neighborhood
from .serializers import (
    FavouriteSerializer,
    ListingCardSerializer,
    ListingDetailSerializer,
    NeighborhoodSerializer,
)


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


class FavouriteListView(generics.ListAPIView):
    """The user's saved listings, including ones that are no longer available."""

    serializer_class = FavouriteSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        # Listing.objects (not .verified) on purpose: saved rooms stay visible, flagged
        # available=false, once rented or unpublished. Scoped to the user's own favourites.
        return (
            Favourite.objects.filter(user=self.request.user)
            .select_related("listing__neighborhood")
            .prefetch_related(
                Prefetch("listing__media", queryset=ListingMedia.objects.order_by("order", "id"))
            )
            .order_by("-created_at", "-id")
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["favourite_ids"] = favourite_ids_for(self.request)
        return context


class FavouriteDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def put(self, request, listing_id):
        listing = get_object_or_404(Listing.verified, pk=listing_id)
        _, created = Favourite.objects.get_or_create(user=request.user, listing=listing)
        return Response(
            {"listing_id": listing.id, "is_favourite": True},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    def delete(self, request, listing_id):
        Favourite.objects.filter(user=request.user, listing_id=listing_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
