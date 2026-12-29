"""Rule-driven compliance templates and client compliance event models."""
from datetime import date

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.clients.models import ClientOrganization
from apps.core.models import BaseModel
from apps.services.models import ServiceCatalog


class ComplianceFrequency(models.TextChoices):
    MONTHLY = "MONTHLY", "Monthly"
    QUARTERLY = "QUARTERLY", "Quarterly"
    ANNUAL = "ANNUAL", "Annual"
    ONE_TIME = "ONE_TIME", "One-Time"


class ComplianceEventStatus(models.TextChoices):
    UPCOMING = "UPCOMING", "Upcoming"
    IN_PROGRESS = "IN_PROGRESS", "In Progress"
    COMPLETED = "COMPLETED", "Completed"
    OVERDUE = "OVERDUE", "Overdue"
    WAIVED = "WAIVED", "Waived"


class ComplianceTemplate(BaseModel):
    """
    Configurable compliance rule template.
    # TODO(CA-VALIDATION): All compliance templates, entity applicability, due days,
    # and reminder lead times must be configured and validated by a practicing CA.
    """

    name = models.CharField(max_length=255)
    service = models.ForeignKey(
        ServiceCatalog,
        on_delete=models.PROTECT,
        related_name="compliance_templates",
    )
    applicable_entity_types = models.JSONField(default=list, blank=True)
    frequency = models.CharField(
        max_length=24,
        choices=ComplianceFrequency.choices,
        default=ComplianceFrequency.MONTHLY,
    )
    default_due_day = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(31)],
        help_text="Configured day-of-month (1-31) clamped to month length; editable by CA.",
    )
    lead_time_days = models.PositiveSmallIntegerField(
        default=15,
        validators=[MinValueValidator(1), MaxValueValidator(365)],
    )
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["name", "service"],
                condition=models.Q(is_deleted=False),
                name="unique_active_compliance_template_name_service",
            )
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.frequency})"


class ComplianceEvent(BaseModel):
    """Scheduled compliance deadline instance for a ClientOrganization."""

    client_org = models.ForeignKey(
        ClientOrganization,
        on_delete=models.CASCADE,
        related_name="compliance_events",
    )
    template = models.ForeignKey(
        ComplianceTemplate,
        on_delete=models.PROTECT,
        related_name="events",
    )
    fy = models.CharField(max_length=16, db_index=True)
    period_key = models.CharField(max_length=32, db_index=True)
    due_date = models.DateField(db_index=True)
    override_date = models.DateField(null=True, blank=True)
    override_reason = models.CharField(max_length=500, blank=True, default="")
    status = models.CharField(
        max_length=24,
        choices=ComplianceEventStatus.choices,
        default=ComplianceEventStatus.UPCOMING,
        db_index=True,
    )

    class Meta:
        ordering = ["due_date", "-created_at"]
        indexes = [
            models.Index(fields=["client_org", "created_at"]),
            models.Index(fields=["client_org", "status"]),
            models.Index(fields=["client_org", "due_date"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["client_org", "template", "period_key"],
                condition=models.Q(is_deleted=False),
                name="unique_active_compliance_event_period",
            )
        ]

    def __str__(self) -> str:
        return f"{self.client_org.name} - {self.template.name} ({self.period_key})"

    @property
    def effective_due_date(self) -> date:
        return self.override_date or self.due_date
