"""DRF serializers for client groups, organizations, contacts, and assignments."""
import re

from rest_framework import serializers

from .models import ClientContact, ClientGroup, ClientOrganization, StaffClientAssignment

_PAN_RE = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")
_GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")


class ClientGroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClientGroup
        fields = ["id", "name", "primary_partner", "notes", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class ClientOrganizationSerializer(serializers.ModelSerializer):
    group_name = serializers.CharField(source="group.name", read_only=True, default=None)

    class Meta:
        model = ClientOrganization
        fields = [
            "id",
            "group",
            "group_name",
            "name",
            "entity_type",
            "pan",
            "gstin",
            "tan",
            "cin",
            "status",
            "email",
            "phone",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "group_name", "created_at", "updated_at"]

    def validate_pan(self, value: str) -> str:
        cleaned = value.strip().upper()
        if cleaned and not _PAN_RE.match(cleaned):
            raise serializers.ValidationError("PAN must be 10 characters (e.g., ABCDE1234F).")
        return cleaned

    def validate_gstin(self, value: str) -> str:
        cleaned = value.strip().upper()
        if cleaned and not _GSTIN_RE.match(cleaned):
            raise serializers.ValidationError("GSTIN must be a valid 15-character identifier.")
        return cleaned


class ClientContactSerializer(serializers.ModelSerializer):
    user_id = serializers.UUIDField(required=False, allow_null=True, write_only=True)
    linked_user_id = serializers.UUIDField(source="user.id", read_only=True, allow_null=True)

    class Meta:
        model = ClientContact
        fields = [
            "id",
            "client_org",
            "user_id",
            "linked_user_id",
            "full_name",
            "email",
            "phone",
            "designation",
            "is_primary",
            "created_at",
        ]
        read_only_fields = ["id", "client_org", "linked_user_id", "created_at"]


class StaffClientAssignmentSerializer(serializers.ModelSerializer):
    staff_user_id = serializers.UUIDField(write_only=True)
    staff_email = serializers.EmailField(source="staff_user.email", read_only=True)
    staff_name = serializers.CharField(source="staff_user.full_name", read_only=True)

    class Meta:
        model = StaffClientAssignment
        fields = [
            "id",
            "client_org",
            "staff_user_id",
            "staff_user",
            "staff_email",
            "staff_name",
            "assignment_role",
            "is_active",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "client_org",
            "staff_user",
            "staff_email",
            "staff_name",
            "is_active",
            "created_at",
        ]
