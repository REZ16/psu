from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("", include("records.urls")),
]
if settings.DEBUG:  # production: serve MEDIA_URL from the web server (see README)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
