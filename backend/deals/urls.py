from django.urls import path

from .views import MyDealDetailView, MyDealListView, PayView, SignStartView, SignView

urlpatterns = [
    path("me/deals/", MyDealListView.as_view(), name="my-deals"),
    path("me/deals/<int:pk>/", MyDealDetailView.as_view(), name="my-deal-detail"),
    path("me/deals/<int:pk>/sign/start/", SignStartView.as_view(), name="my-deal-sign-start"),
    path("me/deals/<int:pk>/sign/", SignView.as_view(), name="my-deal-sign"),
    path("me/deals/<int:pk>/pay/", PayView.as_view(), name="my-deal-pay"),
]
