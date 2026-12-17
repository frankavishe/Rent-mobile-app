from django.urls import path

from . import views

urlpatterns = [
    path("me/moves/defaults/", views.MoveDefaultsView.as_view(), name="move-defaults"),
    path("me/moves/", views.MoveListView.as_view(), name="moves"),
    path("me/moves/<int:pk>/", views.MoveDetailView.as_view(), name="move"),
    path("me/moves/<int:pk>/pay/", views.MovePayView.as_view(), name="move-pay"),
    path("me/moves/<int:pk>/cancel/", views.MoveCancelView.as_view(), name="move-cancel"),
]
