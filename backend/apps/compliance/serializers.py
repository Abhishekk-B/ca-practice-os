"""DRF serializers for compliance templates, events, and Partner date overrides."""
from rest_framework import serializers

from apps.clients.models import EntityType

from .models import ComplianceEvent, ComplianceTemplate


class ComplianceTemplateSerializer(serializers.ModelSerializer):
    service_name = serializers.CharField(source="service.name", read_only=True)

    class Meta:
        model = ComplianceTemplate
        fields = [
            "id",
            "name",
            "service",
            "service_name",
            "applicable_entity_types",
            "frequency",
            "default_due_day",
            "lead_time_days",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "service_name", "created_at"]

    def validate_applicable_entity_types(self, value: list[str]) -> list[str]:
        valid = set(EntityType.values)
        invalid = [item for item in value if item not in valid]
        if invalid:
            raise serializers.ValidationError(f"Unsupported entity types: {', '.join(invalid)}")
        return value


class ComplianceEventSerializer(serializers.ModelSerializer):
    template_name = serializers.CharField(source="template.name", read_only=True)
    client_org_name = serializers.CharField(source="client_org.name", read_only=True)
    effective_due_date = serializers.DateField(read_only=True)

    class Meta:
        model = ComplianceEvent
        fields = [
            "id",
            "client_org",
            "client_org_name",
            "template",
            "template_name",
            "fy",
            "period_key",
            "due_date",
            "override_date",
            "override_reason",
            "effective_due_date",
            "status",
            "created_at",
        ]
        read_only_fields = fields


class ComplianceDateOverrideSerializer(serializers.Serializer):
    override_date = serializers.DateField()
    override_reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
