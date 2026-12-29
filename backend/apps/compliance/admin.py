"""Admin registrations for ComplianceTemplate and ComplianceEvent."""
from django.contrib import admin

from .models import ComplianceEvent, ComplianceTemplate


@admin.register(ComplianceTemplate)
class ComplianceTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "service", "frequency", "default_due_day", "lead_time_days", "is_active")
    list_filter = ("frequency", "is_active")


@admin.register(ComplianceEvent)
class ComplianceEventAdmin(admin.ModelAdmin):
    list_display = ("client_org", "template", "period_key", "due_date", "override_date", "status")
    list_filter = ("status", "fy")
