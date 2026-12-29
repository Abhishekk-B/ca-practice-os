"""Document vault and versioned S3 object tracking models."""
from django.conf import settings
from django.db import models

from apps.clients.models import ClientOrganization
from apps.core.models import BaseModel


class DocumentCategory(models.TextChoices):
    """Standard Indian CA practice document taxonomy."""

    # TODO(CA-VALIDATION): Confirm FY folder taxonomy & retention periods with practicing CA.
    KYC = "KYC", "KYC & Registrations"
    GST = "GST", "GST Returns & Invoices"
    INCOME_TAX = "INCOME_TAX", "Income Tax & TDS"
    AUDIT = "AUDIT", "Audit & Assurance"
    ROC_MCA = "ROC_MCA", "ROC / MCA Filings"
    FINANCIALS = "FINANCIALS", "Financial Statements"
    AGREEMENT = "AGREEMENT", "Agreements & Deeds"
    OTHER = "OTHER", "Other"


class DocumentStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Active"
    ARCHIVED = "ARCHIVED", "Archived"


class ScanStatus(models.TextChoices):
    PENDING = "PENDING", "Pending Upload"
    SCANNING = "SCANNING", "Scanning"
    SAFE = "SAFE", "Safe"
    INFECTED = "INFECTED", "Infected"
    FAILED = "FAILED", "Scan Failed"


class Document(BaseModel):
    """Logical document record scoped to a ClientOrganization and Financial Year."""

    client_org = models.ForeignKey(
        ClientOrganization,
        on_delete=models.CASCADE,
        related_name="documents",
    )
    fy = models.CharField(max_length=16, db_index=True)
    category = models.CharField(
        max_length=32,
        choices=DocumentCategory.choices,
        default=DocumentCategory.OTHER,
        db_index=True,
    )
    title = models.CharField(max_length=255)
    status = models.CharField(
        max_length=24,
        choices=DocumentStatus.choices,
        default=DocumentStatus.ACTIVE,
        db_index=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_documents",
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["client_org", "created_at"]),
            models.Index(fields=["client_org", "status"]),
            models.Index(fields=["client_org", "fy", "category"]),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.fy}) - {self.client_org.name}"


class DocumentVersion(BaseModel):
    """Immutable version metadata for an uploaded file in S3 object storage."""

    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name="versions",
    )
    s3_key = models.CharField(max_length=512, unique=True)
    original_filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=128)
    file_size_bytes = models.BigIntegerField(default=0)
    sha256_hash = models.CharField(max_length=64, blank=True, default="")
    version_no = models.PositiveIntegerField(default=1)
    scan_status = models.CharField(
        max_length=24,
        choices=ScanStatus.choices,
        default=ScanStatus.PENDING,
        db_index=True,
    )
    scanned_at = models.DateTimeField(null=True, blank=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="uploaded_document_versions",
    )
    upload_confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-version_no", "-created_at"]
        indexes = [
            models.Index(fields=["document", "scan_status"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["document", "version_no"],
                condition=models.Q(is_deleted=False),
                name="unique_active_document_version_no",
            )
        ]

    def __str__(self) -> str:
        return f"{self.document.title} v{self.version_no} ({self.scan_status})"
