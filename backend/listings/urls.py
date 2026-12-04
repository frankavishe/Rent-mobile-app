from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import ListingViewSet, NeighborhoodListView

router = SimpleRouter()
router.register("listings", ListingViewSet, basename="listing")

urlpatterns = [
    path("neighborhoods/", NeighborhoodListView.as_view(), name="neighborhood-list"),
    *router.urls,
]
