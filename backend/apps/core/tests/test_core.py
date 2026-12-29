"""Tests for core BaseModel soft-delete behavior, health endpoint, and error envelope."""
import uuid

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole


@pytest.mark.django_db
def test_base_model_uuid_pk_and_soft_delete() -> None:
    user = User.objects.create_user(
        email="partner@firm.in",
        password="StrongPassword123!",
        full_name="Arjun Mehta",
        role=UserRole.PARTNER,
    )
    assert isinstance(user.id, uuid.UUID)
    assert user.created_at is not None
    assert user.updated_at is not None
    assert user.is_deleted is False
    assert user.deleted_at is None

    # Soft delete hides from default manager but preserves in all_objects
    user.delete()
    assert User.objects.filter(id=user.id).exists() is False
    deleted_record = User.all_objects.get(id=user.id)
    assert deleted_record.is_deleted is True
    assert deleted_record.deleted_at is not None

    # Restore brings record back to default manager
    deleted_record.restore()
    assert User.objects.filter(id=user.id).exists() is True
    restored = User.objects.get(id=user.id)
    assert restored.is_deleted is False
    assert restored.deleted_at is None

    # Bulk queryset delete soft-deletes
    User.objects.filter(id=user.id).delete()
    assert User.objects.filter(id=user.id).exists() is False
    assert User.all_objects.dead().filter(id=user.id).exists() is True

    # Hard delete removes permanently
    User.all_objects.get(id=user.id).hard_delete()
    assert User.all_objects.filter(id=user.id).exists() is False


@pytest.mark.django_db
def test_health_check_endpoint() -> None:
    client = APIClient()
    response = client.get(reverse("core:health-check"))
    assert response.status_code == 200
    assert response.data["status"] == "ok"
    assert response.data["checks"]["database"] == "ok"


@pytest.mark.django_db
def test_standardized_error_envelope_on_unauthenticated_request() -> None:
    client = APIClient()
    response = client.get(reverse("accounts:me"))
    assert response.status_code == 401
    assert set(response.data.keys()) == {"code", "message", "field_errors"}
    assert response.data["code"]
