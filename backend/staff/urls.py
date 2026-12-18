from django.urls import path

from . import auth_views
from .views import audit, dashboard, listings, meta, people, scouting

urlpatterns = [
    path("auth/otp/request/", auth_views.OtpRequestView.as_view(), name="staff-otp-request"),
    path("auth/otp/verify/", auth_views.OtpVerifyView.as_view(), name="staff-otp-verify"),
    path("auth/token/refresh/", auth_views.StaffTokenRefreshView.as_view(), name="staff-token-refresh"),
    path("me/", auth_views.MeView.as_view(), name="staff-me"),
    path("meta/", meta.MetaView.as_view(), name="staff-meta"),
    path("dashboard/", dashboard.DashboardView.as_view(), name="staff-dashboard"),
    path("audit/", audit.AuditListView.as_view(), name="staff-audit"),
    *listings.urlpatterns,
    *scouting.urlpatterns,
    *people.urlpatterns,
]
