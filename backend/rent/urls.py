from django.urls import path

from . import views

urlpatterns = [
    path("me/rent/", views.MyRentView.as_view(), name="my-rent"),
    path("me/rent/<int:tenancy_id>/months/", views.MyRentMonthsView.as_view(), name="my-rent-months"),
    path("me/rent/months/<int:pk>/pay/", views.PayRentMonthView.as_view(), name="rent-pay"),
    path("me/rent/payments/<int:pk>/", views.RentPaymentStatusView.as_view(), name="rent-payment"),
]
