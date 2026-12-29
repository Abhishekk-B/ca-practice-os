"""DRF serializers for FeeInvoice, PaymentRecord, and billing actions."""
from decimal import Decimal

from rest_framework import serializers

from .models import BillingType, FeeInvoice, InvoiceStatus, PaymentMode, PaymentRecord


class PaymentRecordSerializer(serializers.ModelSerializer):
    recorded_by_email = serializers.EmailField(
        source="recorded_by.email", read_only=True, allow_null=True
    )

    class Meta:
        model = PaymentRecord
        fields = [
            "id",
            "invoice",
            "amount_received",
            "tds_deducted",
            "payment_mode",
            "reference_no",
            "paid_at",
            "recorded_by",
            "recorded_by_email",
            "notes",
            "created_at",
        ]
        read_only_fields = fields


class FeeInvoiceSerializer(serializers.ModelSerializer):
    client_org_name = serializers.CharField(source="client_org.name", read_only=True)
    payments = PaymentRecordSerializer(many=True, read_only=True)
    amount_settled = serializers.SerializerMethodField()
    balance_due = serializers.SerializerMethodField()

    class Meta:
        model = FeeInvoice
        fields = [
            "id",
            "client_org",
            "client_org_name",
            "invoice_no",
            "billing_type",
            "fy",
            "issue_date",
            "due_date",
            "subtotal",
            "tax_amount",
            "total_amount",
            "amount_settled",
            "balance_due",
            "status",
            "sac_code",
            "line_items_json",
            "sent_at",
            "payments",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "client_org_name",
            "amount_settled",
            "balance_due",
            "sent_at",
            "payments",
            "created_at",
            "updated_at",
        ]

    def get_amount_settled(self, obj: FeeInvoice) -> str:
        settled = sum(
            (p.amount_received + p.tds_deducted for p in obj.payments.all()),
            Decimal("0.00"),
        )
        return f"{settled:.2f}"

    def get_balance_due(self, obj: FeeInvoice) -> str:
        settled = sum(
            (p.amount_received + p.tds_deducted for p in obj.payments.all()),
            Decimal("0.00"),
        )
        balance = max(Decimal("0.00"), obj.total_amount - settled)
        return f"{balance:.2f}"


class FeeInvoiceWriteSerializer(serializers.Serializer):
    client_org = serializers.UUIDField()
    invoice_no = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    billing_type = serializers.ChoiceField(choices=BillingType.choices, default=BillingType.RETAINER)
    fy = serializers.CharField(max_length=16)
    issue_date = serializers.DateField()
    due_date = serializers.DateField()
    subtotal = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=Decimal("0.00"))
    tax_amount = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=Decimal("0.00"), default=Decimal("0.00")
    )
    sac_code = serializers.CharField(max_length=16, required=False, allow_blank=True, default="")
    line_items_json = serializers.ListField(
        child=serializers.DictField(), required=False, default=list
    )


class RecordPaymentSerializer(serializers.Serializer):
    amount_received = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=Decimal("0.00")
    )
    tds_deducted = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=Decimal("0.00"), default=Decimal("0.00")
    )
    payment_mode = serializers.ChoiceField(
        choices=PaymentMode.choices, default=PaymentMode.NEFT_RTGS
    )
    reference_no = serializers.CharField(max_length=128, required=False, allow_blank=True, default="")
    paid_at = serializers.DateTimeField(required=False, allow_null=True, default=None)
    notes = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
