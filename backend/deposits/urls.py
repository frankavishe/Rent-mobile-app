from django.urls import path

from .views import MyDepositDetailView, MyDepositListView, PaymentCallbackView

urlpatterns = [
    path("payments/callback/", PaymentCallbackView.as_view(), name="payment-callback"),
    path("me/deposits/", MyDepositListView.as_view(), name="my-deposits"),
    path("me/deposits/<int:pk>/", MyDepositDetailView.as_view(), name="my-deposit-detail"),
]
