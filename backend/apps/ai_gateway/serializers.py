from rest_framework import serializers

from .models import AIUsageLog


class AIUsageLogSerializer(serializers.ModelSerializer):
    client_org_name = serializers.CharField(
        source="client_org.name", read_only=True, allow_null=True
    )

    class Meta:
        model = AIUsageLog
        fields = [
            "id",
            "client_org",
            "client_org_name",
            "feature",
            "provider",
            "model_name",
            "input_tokens",
            "output_tokens",
            "latency_ms",
            "estimated_cost_inr",
            "created_at",
        ]
        read_only_fields = fields
