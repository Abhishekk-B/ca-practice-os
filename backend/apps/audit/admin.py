"""Admin registration for append-only AuditLog."""
from django.contrib import admin
from django.http import HttpRequest

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "action", "actor_email", "target_type", "target_id", "client_org_id")
    list_filter = ("action", "target_type")
    search_fields = ("actor_email", "target_id", "action")
    readonly_fields = (
        "id",
        "actor",
        "actor_email",
        "client_org_id",
        "action",
        "target_type",
        "target_id",
        "ip_address",
        "diff_json",
        "created_at",
    )

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj=None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj=None) -> bool:
        return False
