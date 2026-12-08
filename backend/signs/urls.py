from django.urls import path

from .views import SignView

urlpatterns = [
    path("signs/<str:code>/", SignView.as_view(), name="sign-resolve"),
]
