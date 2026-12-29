"""Serializers for user notifications."""
from rest_framework import serializers

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            "id",
            "channel",
            "template_key",
            "title",
            "body",
            "is_read",
            "read_at",
            "status",
            "sent_at",
            "payload_json",
            "created_at",
        ]
        read_only_fields = fields
