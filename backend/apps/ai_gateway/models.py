"""AI telemetry and usage cost tracking models."""
from decimal import Decimal

from django.db import models

from apps.clients.models import ClientOrganization
from apps.core.models import BaseModel


class AIFeature(models.TextChoices):
    INVOICE_OCR = "INVOICE_OCR", "Invoice OCR & Extraction"
    RAG_QA = "RAG_QA", "Document RAG Q&A"
    RECON_SUMMARY = "RECON_SUMMARY", "GST Recon Summary"


class AIUsageLog(BaseModel):
    """Per-client token, latency, and estimated INR cost telemetry."""

    client_org = models.ForeignKey(
        ClientOrganization,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="ai_usage_logs",
    )
    feature = models.CharField(max_length=32, choices=AIFeature.choices, db_index=True)
    provider = models.CharField(max_length=64, db_index=True)
    model_name = models.CharField(max_length=128)
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    latency_ms = models.PositiveIntegerField(default=0)
    estimated_cost_inr = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["client_org", "created_at"]),
            models.Index(fields=["feature", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.feature} ({self.provider}/{self.model_name}) - {self.latency_ms}ms"
