"""Append-only AuditLog model tracking sensitive actions."""
import uuid
from typing import Any

from django.conf import settings
from django.db import models


class AuditLogQuerySet(models.QuerySet):
    """QuerySet enforcing append-only immutability on AuditLog rows."""

    def update(self, **kwargs: Any) -> int:
        raise PermissionError("AuditLog entries are append-only and cannot be updated.")

    def delete(self) -> tuple[int, dict[str, int]]:
        raise PermissionError("AuditLog entries are append-only and cannot be deleted.")


class AuditLogManager(models.Manager):
    """Manager returning immutable AuditLogQuerySet."""

    def get_queryset(self) -> AuditLogQuerySet:
        return AuditLogQuerySet(self.model, using=self._db)


class AuditLog(models.Model):
    """Immutable append-only audit trail for security-sensitive events."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_logs",
    )
    actor_email = models.EmailField(blank=True, default="")
    client_org_id = models.UUIDField(null=True, blank=True, db_index=True)
    action = models.CharField(max_length=100, db_index=True)
    target_type = models.CharField(max_length=100, db_index=True)
    target_id = models.CharField(max_length=64, db_index=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    diff_json = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    objects = AuditLogManager()

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["client_org_id", "created_at"]),
            models.Index(fields=["target_type", "target_id"]),
        ]

    def __str__(self) -> str:
        return f"[{self.created_at}] {self.action} on {self.target_type}:{self.target_id}"

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            raise ValueError("AuditLog entries are append-only and cannot be modified.")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise PermissionError("AuditLog entries are append-only and cannot be deleted.")
