from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from deals.views import lease_page

admin.site.site_header = "Digital Dalali — Staff"
admin.site.site_title = "Digital Dalali"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("accounts.urls")),
    path("api/v1/", include("listings.urls")),
    path("api/v1/", include("scouting.urls")),
    path("api/v1/", include("viewings.urls")),
    path("api/v1/", include("deposits.urls")),
    path("api/v1/", include("deals.urls")),
    path("lease/<uuid:token>/", lease_page, name="lease-page"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
