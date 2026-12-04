from django.urls import path

from .views import (
    BookingCreateView,
    MyViewingCancelView,
    MyViewingDetailView,
    MyViewingListView,
    ViewingSlotsView,
)

urlpatterns = [
    path("listings/<int:pk>/viewing-slots/", ViewingSlotsView.as_view(), name="viewing-slots"),
    path("viewings/", BookingCreateView.as_view(), name="viewing-create"),
    path("me/viewings/", MyViewingListView.as_view(), name="my-viewings"),
    path("me/viewings/<int:pk>/", MyViewingDetailView.as_view(), name="my-viewing-detail"),
    path("me/viewings/<int:pk>/cancel/", MyViewingCancelView.as_view(), name="my-viewing-cancel"),
]
