"""Serializers for read-only AuditLog inspection."""
from rest_framework import serializers

from .models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    actor_id = serializers.UUIDField(source="actor.id", read_only=True, allow_null=True)

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "actor_id",
            "actor_email",
            "client_org_id",
            "action",
            "target_type",
            "target_id",
            "ip_address",
            "diff_json",
            "created_at",
        ]
        read_only_fields = fields
