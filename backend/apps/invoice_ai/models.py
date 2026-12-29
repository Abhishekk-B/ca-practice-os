"""ExtractedInvoice model with Decimal precision and HITL verification state."""
from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.clients.models import ClientOrganization
from apps.core.models import BaseModel
from apps.documents.models import DocumentVersion


class ExtractionStatus(models.TextChoices):
    PROCESSING = "PROCESSING", "Processing"
    READY = "READY", "Ready"
    NEEDS_REVIEW = "NEEDS_REVIEW", "Needs Review"
    VERIFIED = "VERIFIED", "Verified"
    FAILED = "FAILED", "Failed"


class ExtractedInvoice(BaseModel):
    """Structured invoice extracted from a SAFE DocumentVersion via ai_gateway."""

    client_org = models.ForeignKey(
        ClientOrganization,
        on_delete=models.CASCADE,
        related_name="extracted_invoices",
    )
    document_version = models.ForeignKey(
        DocumentVersion,
        on_delete=models.CASCADE,
        related_name="extracted_invoices",
    )
    status = models.CharField(
        max_length=24,
        choices=ExtractionStatus.choices,
        default=ExtractionStatus.PROCESSING,
        db_index=True,
    )
    vendor_name = models.CharField(max_length=255, blank=True, default="")
    vendor_gstin = models.CharField(max_length=32, blank=True, default="")
    invoice_no = models.CharField(max_length=128, blank=True, default="")
    invoice_date = models.DateField(null=True, blank=True)
    taxable_value = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    cgst = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    sgst = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    igst = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    grand_total = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    line_items_json = models.JSONField(default=list, blank=True)
    confidence_json = models.JSONField(default=dict, blank=True)
    validation_errors_json = models.JSONField(default=list, blank=True)
    is_verified = models.BooleanField(default=False, db_index=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="verified_invoices",
    )
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["client_org", "created_at"]),
            models.Index(fields=["client_org", "status"]),
        ]

    def __str__(self) -> str:
        return f"ExtractedInvoice {self.invoice_no or self.id} [{self.status}]"
