"""Admin registrations for billing models."""
from django.contrib import admin

from .models import FeeInvoice, PaymentRecord, PaymentWebhookEvent


@admin.register(FeeInvoice)
class FeeInvoiceAdmin(admin.ModelAdmin):
    list_display = ("invoice_no", "client_org", "fy", "total_amount", "status", "due_date")
    list_filter = ("status", "billing_type", "fy")
    search_fields = ("invoice_no", "client_org__name")


@admin.register(PaymentRecord)
class PaymentRecordAdmin(admin.ModelAdmin):
    list_display = ("invoice", "amount_received", "tds_deducted", "payment_mode", "paid_at")
    list_filter = ("payment_mode",)


@admin.register(PaymentWebhookEvent)
class PaymentWebhookEventAdmin(admin.ModelAdmin):
    list_display = ("event_id", "provider", "event_type", "status", "processed_at")
    list_filter = ("status", "provider", "event_type")
