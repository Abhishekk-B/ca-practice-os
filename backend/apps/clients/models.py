"""Client CRM, statutory metadata, and staff assignment models."""
from django.conf import settings
from django.db import models

from apps.core.models import BaseModel


class EntityType(models.TextChoices):
    """Indian business & taxpayer entity classifications."""

    PROPRIETORSHIP = "PROPRIETORSHIP", "Sole Proprietorship"
    PARTNERSHIP = "PARTNERSHIP", "Partnership Firm"
    LLP = "LLP", "Limited Liability Partnership"
    PVT_LTD = "PVT_LTD", "Private Limited Company"
    PUBLIC_LTD = "PUBLIC_LTD", "Public Limited Company"
    HUF = "HUF", "Hindu Undivided Family"
    TRUST = "TRUST", "Trust / NGO"
    SOCIETY = "SOCIETY", "Co-operative Society"
    INDIVIDUAL = "INDIVIDUAL", "Individual"
    OTHER = "OTHER", "Other"


class ClientStatus(models.TextChoices):
    """Lifecycle status of a client organization."""

    PROSPECT = "PROSPECT", "Prospect"
    ONBOARDING = "ONBOARDING", "Onboarding"
    ACTIVE = "ACTIVE", "Active"
    DORMANT = "DORMANT", "Dormant"
    OFFBOARDED = "OFFBOARDED", "Offboarded"


class ClientGroup(BaseModel):
    """Logical family/conglomerate grouping of related client entities."""

    name = models.CharField(max_length=255)
    primary_partner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="led_client_groups",
    )
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["name"]),
        ]

    def __str__(self) -> str:
        return self.name


class ClientOrganization(BaseModel):
    """Primary client entity owning statutory IDs, documents, compliance, and billing."""

    group = models.ForeignKey(
        ClientGroup,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="organizations",
    )
    name = models.CharField(max_length=255)
    entity_type = models.CharField(
        max_length=32,
        choices=EntityType.choices,
        default=EntityType.PVT_LTD,
    )
    pan = models.CharField(max_length=10, blank=True, default="", db_index=True)
    gstin = models.CharField(max_length=15, blank=True, default="", db_index=True)
    tan = models.CharField(max_length=10, blank=True, default="")
    cin = models.CharField(max_length=21, blank=True, default="")
    status = models.CharField(
        max_length=24,
        choices=ClientStatus.choices,
        default=ClientStatus.ACTIVE,
        db_index=True,
    )
    email = models.EmailField(blank=True, default="")
    phone = models.CharField(max_length=20, blank=True, default="")
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"]),
            models.Index(fields=["group", "status"]),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.status})"


class ClientContact(BaseModel):
    """Client representative optionally linked to a Client Portal User."""

    client_org = models.ForeignKey(
        ClientOrganization,
        on_delete=models.CASCADE,
        related_name="contacts",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="client_contacts",
    )
    full_name = models.CharField(max_length=255)
    email = models.EmailField(max_length=255)
    phone = models.CharField(max_length=20, blank=True, default="")
    designation = models.CharField(max_length=120, blank=True, default="")
    is_primary = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_primary", "-created_at"]
        indexes = [
            models.Index(fields=["client_org", "created_at"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["client_org", "user"],
                condition=models.Q(user__isnull=False, is_deleted=False),
                name="unique_active_client_contact_user",
            )
        ]

    def __str__(self) -> str:
        return f"{self.full_name} ({self.client_org.name})"


class StaffClientAssignment(BaseModel):
    """Maps CA firm staff members to authorized ClientOrganizations."""

    client_org = models.ForeignKey(
        ClientOrganization,
        on_delete=models.CASCADE,
        related_name="staff_assignments",
    )
    staff_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="staff_assignments",
    )
    assignment_role = models.CharField(max_length=64, default="ENGAGEMENT_STAFF")
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["client_org", "created_at"]),
            models.Index(fields=["staff_user", "is_active"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["client_org", "staff_user"],
                condition=models.Q(is_deleted=False),
                name="unique_active_staff_client_assignment",
            )
        ]

    def __str__(self) -> str:
        return f"{self.staff_user.email} -> {self.client_org.name}"
