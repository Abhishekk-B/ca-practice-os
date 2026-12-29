from rest_framework import serializers

from .models import ExtractedInvoice


class ExtractedInvoiceSerializer(serializers.ModelSerializer):
    client_org_name = serializers.CharField(source="client_org.name", read_only=True)
    document_id = serializers.UUIDField(source="document_version.document_id", read_only=True)
    original_filename = serializers.CharField(
        source="document_version.original_filename", read_only=True
    )
    verified_by_email = serializers.EmailField(
        source="verified_by.email", read_only=True, allow_null=True
    )

    class Meta:
        model = ExtractedInvoice
        fields = [
            "id",
            "client_org",
            "client_org_name",
            "document_version",
            "document_id",
            "original_filename",
            "status",
            "vendor_name",
            "vendor_gstin",
            "invoice_no",
            "invoice_date",
            "taxable_value",
            "cgst",
            "sgst",
            "igst",
            "grand_total",
            "line_items_json",
            "confidence_json",
            "validation_errors_json",
            "is_verified",
            "verified_by",
            "verified_by_email",
            "verified_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class ExtractInvoiceRequestSerializer(serializers.Serializer):
    document_version_id = serializers.UUIDField()


class VerifyExtractedInvoiceSerializer(serializers.Serializer):
    vendor_name = serializers.CharField(max_length=255, required=False)
    vendor_gstin = serializers.CharField(max_length=32, required=False)
    invoice_no = serializers.CharField(max_length=128, required=False)
    invoice_date = serializers.DateField(required=False, allow_null=True)
    taxable_value = serializers.DecimalField(max_digits=14, decimal_places=2, required=False)
    cgst = serializers.DecimalField(max_digits=14, decimal_places=2, required=False)
    sgst = serializers.DecimalField(max_digits=14, decimal_places=2, required=False)
    igst = serializers.DecimalField(max_digits=14, decimal_places=2, required=False)
    grand_total = serializers.DecimalField(max_digits=14, decimal_places=2, required=False)
    line_items_json = serializers.ListField(
        child=serializers.DictField(), required=False
    )
