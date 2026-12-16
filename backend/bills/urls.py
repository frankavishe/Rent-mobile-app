from django.urls import path

from . import views

urlpatterns = [
    path("me/bills/settings/", views.BillSettingsView.as_view(), name="bill-settings"),
    path("me/bills/lookup/", views.LookupView.as_view(), name="bill-lookup"),
    path("me/bills/purchases/", views.PurchaseListView.as_view(), name="bill-purchases"),
    path("me/bills/purchases/<int:pk>/", views.PurchaseDetailView.as_view(), name="bill-purchase"),
    path("me/bills/purchases/<int:pk>/pay/", views.PurchasePayView.as_view(), name="bill-purchase-pay"),
    path("me/bills/accounts/", views.AccountListView.as_view(), name="bill-accounts"),
    path("me/bills/accounts/<int:pk>/", views.AccountDetailView.as_view(), name="bill-account"),
]
