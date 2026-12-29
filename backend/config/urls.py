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
    path("api/v1/", include("apps.services.urls")),
    path("api/v1/compliance/", include("apps.compliance.urls")),
    path("api/v1/tasks/", include("apps.tasks.urls")),
    path("api/v1/notifications/", include("apps.notifications.urls")),
    path("api/v1/billing/", include("apps.billing.urls")),
    path("api/v1/portal/", include("apps.portal.urls")),
    path("api/v1/ai/", include("apps.ai_gateway.urls")),
    path("api/v1/", include("apps.gst_recon.urls")),
    path("api/v1/", include("apps.invoice_ai.urls")),
    path("api/v1/", include("apps.rag_assistant.urls")),
]
