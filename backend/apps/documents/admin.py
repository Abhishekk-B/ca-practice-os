"""Admin registrations for Document and DocumentVersion."""
from django.contrib import admin

from .models import Document, DocumentVersion


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "client_org", "fy", "category", "status", "is_deleted")
    list_filter = ("category", "status", "fy", "is_deleted")
    search_fields = ("title", "client_org__name")


@admin.register(DocumentVersion)
class DocumentVersionAdmin(admin.ModelAdmin):
    list_display = ("document", "version_no", "original_filename", "scan_status", "scanned_at")
    list_filter = ("scan_status", "is_deleted")
    search_fields = ("original_filename", "s3_key")
