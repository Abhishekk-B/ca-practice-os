"""Root URL configuration for CA PracticeOS."""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("apps.core.urls")),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/audit/", include("apps.audit.urls")),
    path("api/v1/public/", include("apps.public_site.urls")),
    path("api/v1/clients/", include("apps.clients.urls")),
    path("api/v1/", include("apps.documents.urls")),
]
