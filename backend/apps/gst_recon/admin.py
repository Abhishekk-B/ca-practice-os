from django.contrib import admin

from .models import GSTReconItem, GSTReconRun


@admin.register(GSTReconRun)
class GSTReconRunAdmin(admin.ModelAdmin):
    list_display = ("client_org", "period", "tolerance_amount", "status", "created_at")
    list_filter = ("status", "period")


@admin.register(GSTReconItem)
class GSTReconItemAdmin(admin.ModelAdmin):
    list_display = ("run", "match_status", "created_at")
    list_filter = ("match_status",)
