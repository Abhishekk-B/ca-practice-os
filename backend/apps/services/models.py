"""Service catalog, client subscriptions, and onboarding checklist models."""
from django.conf import settings
from django.db import models

from apps.clients.models import ClientOrganization
from apps.core.models import BaseModel


class ServiceCategory(models.TextChoices):
    GST = "GST", "GST Compliance & Advisory"
    INCOME_TAX = "INCOME_TAX", "Income Tax & TDS"
    AUDIT = "AUDIT", "Audit & Assurance"
    ROC_MCA = "ROC_MCA", "ROC / MCA Secretarial"
    ACCOUNTING = "ACCOUNTING", "Bookkeeping & MIS"
    ADVISORY = "ADVISORY", "Advisory & Virtual CFO"
    OTHER = "OTHER", "Other"


class ServiceFrequency(models.TextChoices):
    MONTHLY = "MONTHLY", "Monthly"
    QUARTERLY = "QUARTERLY", "Quarterly"
    ANNUAL = "ANNUAL", "Annual"
    ONE_TIME = "ONE_TIME", "One-Time"


class FeeType(models.TextChoices):
    RETAINER = "RETAINER", "Monthly/Periodic Retainer"
    MILESTONE = "MILESTONE", "Milestone Based"
    FIXED = "FIXED", "Fixed Engagement Fee"
    HOURLY = "HOURLY", "Time & Material"


class ServiceCatalog(BaseModel):
    """Master catalog of CA firm service offerings."""

    name = models.CharField(max_length=255)
    category = models.CharField(
        max_length=32,
        choices=ServiceCategory.choices,
        default=ServiceCategory.OTHER,
        db_index=True,
    )
    frequency = models.CharField(
        max_length=24,
        choices=ServiceFrequency.choices,
        default=ServiceFrequency.MONTHLY,
    )
    default_fee_type = models.CharField(
        max_length=24,
        choices=FeeType.choices,
        default=FeeType.RETAINER,
    )
    default_checklist_json = models.JSONField(default=list, blank=True)
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["category", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["name"],
                condition=models.Q(is_deleted=False),
                name="unique_active_service_catalog_name",
            )
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.frequency})"


class ClientServiceSubscription(BaseModel):
    """Links a ClientOrganization to an active recurring or one-time CA service."""

    client_org = models.ForeignKey(
        ClientOrganization,
        on_delete=models.CASCADE,
        related_name="service_subscriptions",
    )
    service = models.ForeignKey(
        ServiceCatalog,
        on_delete=models.PROTECT,
        related_name="subscriptions",
    )
    start_date = models.DateField()
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["client_org", "created_at"]),
            models.Index(fields=["client_org", "is_active"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["client_org", "service"],
                condition=models.Q(is_deleted=False, is_active=True),
                name="unique_active_client_service_subscription",
            )
        ]

    def __str__(self) -> str:
        return f"{self.client_org.name} -> {self.service.name}"


class OnboardingChecklistItem(BaseModel):
    """Client onboarding checklist item initialized when subscribing to a service."""

    client_org = models.ForeignKey(
        ClientOrganization,
        on_delete=models.CASCADE,
        related_name="onboarding_items",
    )
    subscription = models.ForeignKey(
        ClientServiceSubscription,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="checklist_items",
    )
    title = models.CharField(max_length=255)
    is_completed = models.BooleanField(default=False, db_index=True)
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="completed_onboarding_items",
    )
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["client_org", "created_at"]),
            models.Index(fields=["client_org", "is_completed"]),
        ]

    def __str__(self) -> str:
        return f"{self.client_org.name}: {self.title}"
