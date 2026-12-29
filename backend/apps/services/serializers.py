"""DRF serializers for service catalog, subscriptions, and onboarding checklists."""
from rest_framework import serializers

from .models import ClientServiceSubscription, OnboardingChecklistItem, ServiceCatalog


class ServiceCatalogSerializer(serializers.ModelSerializer):
    class Meta:
        model = ServiceCatalog
        fields = [
            "id",
            "name",
            "category",
            "frequency",
            "default_fee_type",
            "default_checklist_json",
            "description",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class ClientServiceSubscriptionSerializer(serializers.ModelSerializer):
    service_name = serializers.CharField(source="service.name", read_only=True)
    client_org_name = serializers.CharField(source="client_org.name", read_only=True)

    class Meta:
        model = ClientServiceSubscription
        fields = [
            "id",
            "client_org",
            "client_org_name",
            "service",
            "service_name",
            "start_date",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "client_org_name", "service_name", "created_at"]


class SubscribeClientServiceSerializer(serializers.Serializer):
    client_org_id = serializers.UUIDField(required=False)
    service_id = serializers.UUIDField()
    start_date = serializers.DateField(required=False, allow_null=True, default=None)


class OnboardingChecklistItemSerializer(serializers.ModelSerializer):
    completed_by_email = serializers.EmailField(
        source="completed_by.email", read_only=True, allow_null=True
    )

    class Meta:
        model = OnboardingChecklistItem
        fields = [
            "id",
            "client_org",
            "subscription",
            "title",
            "is_completed",
            "completed_by",
            "completed_by_email",
            "completed_at",
            "created_at",
        ]
        read_only_fields = fields


class ToggleChecklistSerializer(serializers.Serializer):
    is_completed = serializers.BooleanField()
