"""Django admin registrations for accounts."""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import TOTPDevice, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ("-created_at",)
    list_display = ("email", "full_name", "role", "is_active", "mfa_enabled", "is_deleted")
    list_filter = ("role", "is_active", "mfa_enabled", "is_deleted")
    search_fields = ("email", "full_name")

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Profile & Role", {"fields": ("full_name", "phone", "role")}),
        ("Security", {"fields": ("mfa_enabled", "is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Soft Delete", {"fields": ("is_deleted", "deleted_at")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "full_name", "role", "password1", "password2"),
            },
        ),
    )


@admin.register(TOTPDevice)
class TOTPDeviceAdmin(admin.ModelAdmin):
    list_display = ("user", "is_confirmed", "confirmed_at", "is_deleted")
    list_filter = ("is_confirmed", "is_deleted")
    search_fields = ("user__email",)
