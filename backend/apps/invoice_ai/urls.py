from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import ExtractedInvoiceViewSet, ExtractInvoiceStartView

app_name = "invoice_ai"

router = DefaultRouter()
router.register("invoices/extracted", ExtractedInvoiceViewSet, basename="extracted-invoice")

urlpatterns = [
    path(
        "clients/<uuid:client_id>/invoices/extract/",
        ExtractInvoiceStartView.as_view(),
        name="client-invoice-extract",
    ),
    path("", include(router.urls)),
]
