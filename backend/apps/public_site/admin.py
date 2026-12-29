"""Admin registration for FirmProfile."""
from django.contrib import admin

from .models import FirmProfile


@admin.register(FirmProfile)
class FirmProfileAdmin(admin.ModelAdmin):
    list_display = ("firm_name", "icai_registration_no", "is_published", "updated_at")
    list_filter = ("is_published",)
