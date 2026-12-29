"""Maker-checker task, comment, and time-logging models."""
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from apps.clients.models import ClientOrganization
from apps.compliance.models import ComplianceEvent
from apps.core.models import BaseModel


class TaskStatus(models.TextChoices):
    NOT_STARTED = "NOT_STARTED", "Not Started"
    IN_PROGRESS = "IN_PROGRESS", "In Progress"
    UNDER_REVIEW = "UNDER_REVIEW", "Under Review"
    CHANGES_REQUESTED = "CHANGES_REQUESTED", "Changes Requested"
    APPROVED = "APPROVED", "Approved"
    COMPLETED = "COMPLETED", "Completed"


class ExternalTaskStatus(models.TextChoices):
    DOCUMENTS_PENDING = "DOCUMENTS_PENDING", "Documents Pending"
    IN_PROGRESS = "IN_PROGRESS", "In Progress"
    COMPLETED = "COMPLETED", "Completed"


class TaskPriority(models.TextChoices):
    LOW = "LOW", "Low"
    MEDIUM = "MEDIUM", "Medium"
    HIGH = "HIGH", "High"
    URGENT = "URGENT", "Urgent"


EXTERNAL_STATUS_MAP: dict[str, str] = {
    TaskStatus.NOT_STARTED: ExternalTaskStatus.DOCUMENTS_PENDING,
    TaskStatus.IN_PROGRESS: ExternalTaskStatus.IN_PROGRESS,
    TaskStatus.UNDER_REVIEW: ExternalTaskStatus.IN_PROGRESS,
    TaskStatus.CHANGES_REQUESTED: ExternalTaskStatus.IN_PROGRESS,
    TaskStatus.APPROVED: ExternalTaskStatus.IN_PROGRESS,
    TaskStatus.COMPLETED: ExternalTaskStatus.COMPLETED,
}


class Task(BaseModel):
    """Maker-checker engagement task linked to a ClientOrganization."""

    client_org = models.ForeignKey(
        ClientOrganization,
        on_delete=models.CASCADE,
        related_name="tasks",
    )
    compliance_event = models.ForeignKey(
        ComplianceEvent,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="tasks",
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_tasks",
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="review_tasks",
    )
    approver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_tasks",
    )
    status = models.CharField(
        max_length=24,
        choices=TaskStatus.choices,
        default=TaskStatus.NOT_STARTED,
        db_index=True,
    )
    external_status = models.CharField(
        max_length=24,
        choices=ExternalTaskStatus.choices,
        default=ExternalTaskStatus.DOCUMENTS_PENDING,
        db_index=True,
    )
    priority = models.CharField(
        max_length=16,
        choices=TaskPriority.choices,
        default=TaskPriority.MEDIUM,
        db_index=True,
    )
    due_date = models.DateField(null=True, blank=True, db_index=True)

    class Meta:
        ordering = ["due_date", "-created_at"]
        indexes = [
            models.Index(fields=["client_org", "created_at"]),
            models.Index(fields=["client_org", "status"]),
            models.Index(fields=["assignee", "status"]),
        ]

    def __str__(self) -> str:
        return f"{self.title} [{self.status}]"


class TaskComment(BaseModel):
    """Internal staff notes or external client-visible comments on a Task."""

    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        related_name="comments",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="task_comments",
    )
    body = models.TextField()
    is_internal = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["task", "is_internal", "created_at"]),
        ]

    def __str__(self) -> str:
        scope = "Internal" if self.is_internal else "External"
        return f"{scope} comment on {self.task_id}"


class TimeLog(BaseModel):
    """Staff billable/non-billable time entry on a Task."""

    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        related_name="time_logs",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="time_logs",
    )
    logged_date = models.DateField()
    minutes = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    notes = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        ordering = ["-logged_date", "-created_at"]
        indexes = [
            models.Index(fields=["task", "logged_date"]),
        ]

    def __str__(self) -> str:
        return f"{self.user.email} - {self.minutes}m on {self.task_id}"
