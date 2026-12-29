from django.apps import AppConfig


class InvoiceAiConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.invoice_ai"
    verbose_name = "Invoice OCR & HITL Verification"