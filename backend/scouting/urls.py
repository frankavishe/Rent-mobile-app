from django.urls import path

from . import views

urlpatterns = [
    path("landlord-requests/", views.LandlordRequestCreateView.as_view(), name="landlord-request-create"),
    path("me/landlord-requests/", views.MyLandlordRequestListView.as_view(), name="my-landlord-requests"),
    path("scout/assignments/", views.AssignmentListView.as_view(), name="scout-assignments"),
    path("scout/assignments/<int:pk>/", views.AssignmentDetailView.as_view(), name="scout-assignment"),
    path(
        "scout/assignments/<int:pk>/visit/", views.VisitSubmitView.as_view(), name="scout-visit-submit"
    ),
]
