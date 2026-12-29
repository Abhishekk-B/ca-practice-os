"""DRF serializers for document metadata and 2-step upload/download contracts."""
from rest_framework import serializers

from .models import Document, DocumentCategory, DocumentVersion


class DocumentVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentVersion
        fields = [
            "id",
            "version_no",
            "original_filename",
            "content_type",
            "file_size_bytes",
            "sha256_hash",
            "scan_status",
            "scanned_at",
            "upload_confirmed_at",
            "created_at",
        ]
        read_only_fields = fields


class DocumentSerializer(serializers.ModelSerializer):
    versions = DocumentVersionSerializer(many=True, read_only=True)
    client_org_name = serializers.CharField(source="client_org.name", read_only=True)

    class Meta:
        model = Document
        fields = [
            "id",
            "client_org",
            "client_org_name",
            "fy",
            "category",
            "title",
            "status",
            "versions",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class UploadUrlRequestSerializer(serializers.Serializer):
    fy = serializers.CharField(max_length=16)
    category = serializers.ChoiceField(
        choices=DocumentCategory.choices,
        default=DocumentCategory.OTHER,
    )
    title = serializers.CharField(max_length=255)
    filename = serializers.CharField(max_length=255)
    content_type = serializers.CharField(max_length=128)
    file_size_bytes = serializers.IntegerField(min_value=0, required=False, default=0)
    sha256_hash = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    document_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    file_header_b64 = serializers.CharField(max_length=1024, required=False, allow_blank=True, default="")


class ConfirmUploadSerializer(serializers.Serializer):
    version_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    sha256_hash = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    file_header_b64 = serializers.CharField(max_length=1024, required=False, allow_blank=True, default="")
