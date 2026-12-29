from django.contrib import admin

from .models import ExtractedInvoice


@admin.register(ExtractedInvoice)
class ExtractedInvoiceAdmin(admin.ModelAdmin):
    list_display = ("invoice_no", "vendor_gstin", "client_org", "grand_total", "status", "is_verified")
    list_filter = ("status", "is_verified")
