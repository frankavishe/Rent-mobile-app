from django.urls import path

from . import views

urlpatterns = [
    path("me/deals/<int:deal_id>/financing/", views.DealFinancingView.as_view(), name="deal-financing"),
    path("me/deals/<int:deal_id>/financing/apply/", views.DealFinancingApplyView.as_view(), name="deal-financing-apply"),
    path("me/financing/<int:pk>/accept/", views.ApplicationAcceptView.as_view(), name="financing-accept"),
    path("me/financing/<int:pk>/withdraw/", views.ApplicationWithdrawView.as_view(), name="financing-withdraw"),
    path("financing/callback/", views.LenderCallbackView.as_view(), name="financing-callback"),
]
