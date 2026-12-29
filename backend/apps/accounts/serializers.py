"""DRF serializers for authentication and user profile endpoints."""
from rest_framework import serializers

from .models import User


class UserMeSerializer(serializers.ModelSerializer):
    """Read-only representation of the authenticated user."""

    is_ca_staff = serializers.BooleanField(read_only=True)
    is_client_user = serializers.BooleanField(read_only=True)
    mfa_required = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "phone",
            "role",
            "is_ca_staff",
            "is_client_user",
            "mfa_enabled",
            "mfa_required",
            "created_at",
        ]
        read_only_fields = fields


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class MFALoginVerifySerializer(serializers.Serializer):
    challenge_token = serializers.CharField()
    code = serializers.CharField(min_length=6, max_length=8)


class TOTPConfirmSerializer(serializers.Serializer):
    code = serializers.CharField(min_length=6, max_length=8)


class TOTPDisableSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False)
