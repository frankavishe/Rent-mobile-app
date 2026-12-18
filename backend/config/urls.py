from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path

from deals.views import lease_page
from signs.views import assetlinks, sign_page

admin.site.site_header = "Digital Dalali — Staff"
admin.site.site_title = "Digital Dalali"
# Phase 8: the staff web replaces the admin; until parity it is a superuser-only fallback (R13).
admin.site.has_permission = lambda request: request.user.is_active and request.user.is_superuser

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/staff/", include("staff.urls")),
    path("api/v1/", include("accounts.urls")),
    path("api/v1/", include("listings.urls")),
    path("api/v1/", include("scouting.urls")),
    path("api/v1/", include("viewings.urls")),
    path("api/v1/", include("deposits.urls")),
    path("api/v1/", include("deals.urls")),
    path("api/v1/", include("signs.urls")),
    path("api/v1/", include("rent.urls")),
    path("api/v1/", include("bills.urls")),
    path("api/v1/", include("moving.urls")),
    path("api/v1/", include("financing.urls")),
    path("lease/<uuid:token>/", lease_page, name="lease-page"),
    # Printed links have no trailing slash; answer both forms without a redirect.
    re_path(r"^s/(?P<code>[A-Za-z0-9-]+)/?$", sign_page, name="sign-page"),
    path(".well-known/assetlinks.json", assetlinks, name="assetlinks"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
