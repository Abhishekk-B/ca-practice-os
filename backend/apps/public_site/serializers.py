"""Serializers for public firm profile and prospect inquiry submission."""
from rest_framework import serializers

from apps.clients.models import EntityType


class PublicInquirySerializer(serializers.Serializer):
    organization_name = serializers.CharField(max_length=255)
    contact_name = serializers.CharField(max_length=255)
    email = serializers.EmailField(max_length=255)
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")
    entity_type = serializers.ChoiceField(
        choices=EntityType.choices,
        required=False,
        default=EntityType.OTHER,
    )
    notes = serializers.CharField(required=False, allow_blank=True, default="", max_length=2000)
