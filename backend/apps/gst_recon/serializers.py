from decimal import Decimal

from rest_framework import serializers

from .models import GSTReconItem, GSTReconRun


class GSTReconItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = GSTReconItem
        fields = [
            "id",
            "match_status",
            "books_data_json",
            "portal_data_json",
            "diff_json",
            "created_at",
        ]
        read_only_fields = fields


class GSTReconRunSerializer(serializers.ModelSerializer):
    client_org_name = serializers.CharField(source="client_org.name", read_only=True)
    items = GSTReconItemSerializer(many=True, read_only=True)

    class Meta:
        model = GSTReconRun
        fields = [
            "id",
            "client_org",
            "client_org_name",
            "period",
            "tolerance_amount",
            "status",
            "summary_json",
            "error_message",
            "items",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class CreateGSTReconRunSerializer(serializers.Serializer):
    period = serializers.CharField(max_length=16)
    tolerance_amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal("0.00"),
        default=Decimal("2.00"),
    )
    books_rows = serializers.ListField(
        child=serializers.DictField(), required=False, default=None, allow_null=True
    )
    portal_rows = serializers.ListField(
        child=serializers.DictField(), required=False, default=None, allow_null=True
    )
