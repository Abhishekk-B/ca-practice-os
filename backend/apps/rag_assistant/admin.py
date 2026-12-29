from django.contrib import admin

from .models import DocumentChunk


@admin.register(DocumentChunk)
class DocumentChunkAdmin(admin.ModelAdmin):
    list_display = ("client_org", "document_version", "page_number", "chunk_index", "created_at")
    list_filter = ("client_org",)
