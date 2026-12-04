from django.urls import path

from . import views

urlpatterns = [
    path("landlord-requests/", views.LandlordRequestCreateView.as_view(), name="landlord-request-create"),
    path("me/landlord-requests/", views.MyLandlordRequestListView.as_view(), name="my-landlord-requests"),
]
