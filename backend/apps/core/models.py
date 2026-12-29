"""Core abstract models and soft-delete managers."""
import uuid
from typing import Any

from django.db import models
from django.utils import timezone


class SoftDeleteQuerySet(models.QuerySet):
    """QuerySet supporting soft-delete and restore operations."""

    def delete(self) -> tuple[int, dict[str, int]]:
        """Soft-delete all rows in the queryset instead of removing them."""
        now = timezone.now()
        updated = super().update(is_deleted=True, deleted_at=now)
        return updated, {self.model._meta.label: updated}

    def hard_delete(self) -> tuple[int, dict[str, int]]:
        """Permanently delete rows from the database."""
        return super().delete()

    def alive(self) -> "SoftDeleteQuerySet":
        """Filter to non-deleted records."""
        return self.filter(is_deleted=False)

    def dead(self) -> "SoftDeleteQuerySet":
        """Filter to soft-deleted records."""
        return self.filter(is_deleted=True)

    def restore(self) -> int:
        """Restore soft-deleted records in the queryset."""
        return super().update(is_deleted=False, deleted_at=None)


class _BaseSoftDeleteManager(models.Manager):
    """Shared manager helpers delegating queryset methods cleanly."""

    def alive(self) -> SoftDeleteQuerySet:
        return self.get_queryset().alive()

    def dead(self) -> SoftDeleteQuerySet:
        return self.get_queryset().dead()

    def restore(self) -> int:
        return self.get_queryset().restore()

    def hard_delete(self) -> tuple[int, dict[str, int]]:
        return self.get_queryset().hard_delete()


class SoftDeleteManager(_BaseSoftDeleteManager):
    """Default manager that excludes soft-deleted records."""

    def get_queryset(self) -> SoftDeleteQuerySet:
        return SoftDeleteQuerySet(self.model, using=self._db).filter(is_deleted=False)


class AllObjectsManager(_BaseSoftDeleteManager):
    """Manager that includes both active and soft-deleted records."""

    def get_queryset(self) -> SoftDeleteQuerySet:
        return SoftDeleteQuerySet(self.model, using=self._db)


class BaseModel(models.Model):
    """Abstract base model with UUID PK, audit timestamps, and soft delete."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_deleted = models.BooleanField(default=False, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        abstract = True
        ordering = ["-created_at"]

    def delete(self, using: Any = None, keep_parents: bool = False) -> tuple[int, dict[str, int]]:
        """Soft-delete this instance instead of issuing a SQL DELETE."""
        self.is_deleted = True
        self.deleted_at = timezone.now()
        self.save(update_fields=["is_deleted", "deleted_at", "updated_at"], using=using)
        return 1, {self._meta.label: 1}

    def hard_delete(self, using: Any = None, keep_parents: bool = False) -> tuple[int, dict[str, int]]:
        """Permanently delete this instance from the database."""
        return super().delete(using=using, keep_parents=keep_parents)

    def restore(self, using: Any = None) -> None:
        """Restore a previously soft-deleted instance."""
        self.is_deleted = False
        self.deleted_at = None
        self.save(update_fields=["is_deleted", "deleted_at", "updated_at"], using=using)
