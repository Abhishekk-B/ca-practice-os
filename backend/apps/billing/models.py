"""Billing, fee invoice, payment, TDS, and webhook idempotency models."""
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from apps.clients.models import ClientOrganization
from apps.core.models import BaseModel


class BillingType(models.TextChoices):
    RETAINER = "RETAINER", "Retainer"
    MILESTONE = "MILESTONE", "Milestone"


class InvoiceStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    SENT = "SENT", "Sent"
    PARTIALLY_PAID = "PARTIALLY_PAID", "Partially Paid"
    PAID = "PAID", "Paid"
    OVERDUE = "OVERDUE", "Overdue"
    VOID = "VOID", "Void"


class PaymentMode(models.TextChoices):
    UPI = "UPI", "UPI"
    NEFT_RTGS = "NEFT_RTGS", "NEFT / RTGS"
    IMPS = "IMPS", "IMPS"
    CHEQUE = "CHEQUE", "Cheque"
    RAZORPAY = "RAZORPAY", "Razorpay Gateway"
    CASH = "CASH", "Cash"
    OTHER = "OTHER", "Other"


class WebhookStatus(models.TextChoices):
    RECEIVED = "RECEIVED", "Received"
    PROCESSED = "PROCESSED", "Processed"
    IGNORED = "IGNORED", "Ignored"
    FAILED = "FAILED", "Failed"


class FeeInvoice(BaseModel):
    """
    Client fee invoice with Decimal monetary precision.
    # TODO(CA-VALIDATION): Confirm firm invoice numbering series, SAC codes,
    # GST treatment (CGST/SGST vs IGST), and out-of-pocket reimbursement rules with CA.
    """

    client_org = models.ForeignKey(
        ClientOrganization,
        on_delete=models.CASCADE,
        related_name="fee_invoices",
    )
    invoice_no = models.CharField(max_length=64)
    billing_type = models.CharField(
        max_length=24,
        choices=BillingType.choices,
        default=BillingType.RETAINER,
    )
    fy = models.CharField(max_length=16, db_index=True)
    issue_date = models.DateField()
    due_date = models.DateField(db_index=True)
    subtotal = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    tax_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    total_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    status = models.CharField(
        max_length=24,
        choices=InvoiceStatus.choices,
        default=InvoiceStatus.DRAFT,
        db_index=True,
    )
    sac_code = models.CharField(max_length=16, blank=True, default="")
    line_items_json = models.JSONField(default=list, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-issue_date", "-created_at"]
        indexes = [
            models.Index(fields=["client_org", "created_at"]),
            models.Index(fields=["client_org", "status"]),
            models.Index(fields=["client_org", "due_date"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["invoice_no"],
                condition=models.Q(is_deleted=False),
                name="unique_active_fee_invoice_no",
            )
        ]

    def __str__(self) -> str:
        return f"{self.invoice_no} ({self.client_org.name}) - {self.total_amount}"


class PaymentRecord(BaseModel):
    """Payment and TDS deduction ledger entry linked to a FeeInvoice."""

    invoice = models.ForeignKey(
        FeeInvoice,
        on_delete=models.CASCADE,
        related_name="payments",
    )
    amount_received = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    tds_deducted = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    payment_mode = models.CharField(
        max_length=24,
        choices=PaymentMode.choices,
        default=PaymentMode.NEFT_RTGS,
    )
    reference_no = models.CharField(max_length=128, blank=True, default="", db_index=True)
    paid_at = models.DateTimeField()
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="recorded_payments",
    )
    notes = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        ordering = ["-paid_at", "-created_at"]
        indexes = [
            models.Index(fields=["invoice", "paid_at"]),
        ]

    def __str__(self) -> str:
        return f"Payment {self.amount_received} + TDS {self.tds_deducted} on {self.invoice.invoice_no}"


class PaymentWebhookEvent(BaseModel):
    """Durable, deduplicated payment gateway webhook event log."""

    provider = models.CharField(max_length=32, default="razorpay", db_index=True)
    event_id = models.CharField(max_length=128, unique=True)
    event_type = models.CharField(max_length=64, db_index=True)
    payload_json = models.JSONField(default=dict)
    status = models.CharField(
        max_length=24,
        choices=WebhookStatus.choices,
        default=WebhookStatus.RECEIVED,
        db_index=True,
    )
    processed_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.provider}:{self.event_id} ({self.status})"
