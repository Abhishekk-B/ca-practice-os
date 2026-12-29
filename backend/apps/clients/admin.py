"""Admin registrations for client CRM models."""
from django.contrib import admin

from .models import ClientContact, ClientGroup, ClientOrganization, StaffClientAssignment


@admin.register(ClientGroup)
class ClientGroupAdmin(admin.ModelAdmin):
    list_display = ("name", "primary_partner", "is_deleted", "created_at")
    search_fields = ("name",)


@admin.register(ClientOrganization)
class ClientOrganizationAdmin(admin.ModelAdmin):
    list_display = ("name", "entity_type", "status", "pan", "gstin", "is_deleted")
    list_filter = ("status", "entity_type", "is_deleted")
    search_fields = ("name", "pan", "gstin")


@admin.register(ClientContact)
class ClientContactAdmin(admin.ModelAdmin):
    list_display = ("full_name", "email", "client_org", "is_primary", "is_deleted")
    list_filter = ("is_primary", "is_deleted")
    search_fields = ("full_name", "email", "client_org__name")


@admin.register(StaffClientAssignment)
class StaffClientAssignmentAdmin(admin.ModelAdmin):
    list_display = ("staff_user", "client_org", "assignment_role", "is_active", "is_deleted")
    list_filter = ("is_active", "is_deleted")
    search_fields = ("staff_user__email", "client_org__name")
