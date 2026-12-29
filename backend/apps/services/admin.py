"""Admin registrations for services, subscriptions, and onboarding checklists."""
from django.contrib import admin

from .models import ClientServiceSubscription, OnboardingChecklistItem, ServiceCatalog


@admin.register(ServiceCatalog)
class ServiceCatalogAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "frequency", "default_fee_type", "is_active")
    list_filter = ("category", "frequency", "is_active")


@admin.register(ClientServiceSubscription)
class ClientServiceSubscriptionAdmin(admin.ModelAdmin):
    list_display = ("client_org", "service", "start_date", "is_active")
    list_filter = ("is_active", "service__category")


@admin.register(OnboardingChecklistItem)
class OnboardingChecklistItemAdmin(admin.ModelAdmin):
    list_display = ("title", "client_org", "is_completed", "completed_by")
    list_filter = ("is_completed",)
