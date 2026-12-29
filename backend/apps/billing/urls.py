from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import FeeInvoiceViewSet, PaymentWebhookView, ReceivablesAgingSummaryView

app_name = "billing"

router = DefaultRouter()
router.register("invoices", FeeInvoiceViewSet, basename="fee-invoice")

urlpatterns = [
    path("aging-summary/", ReceivablesAgingSummaryView.as_view(), name="aging-summary"),
    path("webhooks/payment/", PaymentWebhookView.as_view(), name="payment-webhook"),
    path("", include(router.urls)),
]
