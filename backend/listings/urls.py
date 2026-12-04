from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import FavouriteDetailView, FavouriteListView, ListingViewSet, NeighborhoodListView

router = SimpleRouter()
router.register("listings", ListingViewSet, basename="listing")

urlpatterns = [
    path("neighborhoods/", NeighborhoodListView.as_view(), name="neighborhood-list"),
    path("me/favourites/", FavouriteListView.as_view(), name="favourite-list"),
    path("me/favourites/<int:listing_id>/", FavouriteDetailView.as_view(), name="favourite-detail"),
    *router.urls,
]
