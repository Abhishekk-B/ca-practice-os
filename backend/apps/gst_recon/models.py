"""Models for deterministic GST reconciliation runs and line-level diffs."""
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from apps.clients.models import ClientOrganization
from apps.core.models import BaseModel


class ReconRunStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    PROCESSING = "PROCESSING", "Processing"
    COMPLETED = "COMPLETED", "Completed"
    FAILED = "FAILED", "Failed"


class ReconMatchStatus(models.TextChoices):
    EXACT_MATCH = "EXACT_MATCH", "Exact Match"
    TOLERANCE_MATCH = "TOLERANCE_MATCH", "Matched Within Tolerance"
    VALUE_DATE_MISMATCH = "VALUE_DATE_MISMATCH", "Value / Date Mismatch"
    MISSING_IN_PORTAL = "MISSING_IN_PORTAL", "Missing in Portal (GSTR-2B)"
    MISSING_IN_BOOKS = "MISSING_IN_BOOKS", "Missing in Books (Purchase Register)"


class GSTReconRun(BaseModel):
    """
    Asynchronous GST reconciliation run scoped to a ClientOrganization.
    # TODO(CA-VALIDATION): Confirm default rupee rounding tolerance, FY prefix stripping
    # patterns, credit/debit note handling, and RCM rules with a practicing CA.
    """

    client_org = models.ForeignKey(
        ClientOrganization,
        on_delete=models.CASCADE,
        related_name="gst_recon_runs",
    )
    initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="initiated_gst_recon_runs",
    )
    period = models.CharField(max_length=16, db_index=True)
    tolerance_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("2.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    status = models.CharField(
        max_length=24,
        choices=ReconRunStatus.choices,
        default=ReconRunStatus.PENDING,
        db_index=True,
    )
    books_payload_json = models.JSONField(default=list, blank=True)
    portal_payload_json = models.JSONField(default=list, blank=True)
    summary_json = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["client_org", "created_at"]),
            models.Index(fields=["client_org", "status"]),
        ]

    def __str__(self) -> str:
        return f"GST Recon {self.client_org.name} ({self.period}) [{self.status}]"


class GSTReconItem(BaseModel):
    """Individual reconciliation result row for a GSTReconRun."""

    run = models.ForeignKey(
        GSTReconRun,
        on_delete=models.CASCADE,
        related_name="items",
    )
    match_status = models.CharField(
        max_length=32,
        choices=ReconMatchStatus.choices,
        db_index=True,
    )
    books_data_json = models.JSONField(default=dict, blank=True)
    portal_data_json = models.JSONField(default=dict, blank=True)
    diff_json = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["run", "match_status"]),
        ]

    def __str__(self) -> str:
        return f"{self.run_id}: {self.match_status}"
