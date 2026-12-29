"""Tests for append-only AuditLog immutability and Partner-scoped read access."""
import uuid

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.audit.services import log_audit_event


@pytest.mark.django_db
def test_audit_log_is_append_only() -> None:
    partner = User.objects.create_user(
        email="partner@firm.in",
        password="StrongPassword123!",
        full_name="Partner One",
        role=UserRole.PARTNER,
    )
    entry = log_audit_event(
        actor=partner,
        action="TEST_EVENT",
        target_type="ClientOrganization",
        target_id=uuid.uuid4(),
        ip_address="127.0.0.1",
        diff_json={"field": "value"},
    )
    assert entry.actor_email == "partner@firm.in"

    with pytest.raises(ValueError, match="append-only"):
        entry.action = "TAMPERED"
        entry.save()

    with pytest.raises(PermissionError, match="append-only"):
        entry.delete()

    with pytest.raises(PermissionError, match="append-only"):
        AuditLog.objects.filter(id=entry.id).update(action="TAMPERED")

    with pytest.raises(PermissionError, match="append-only"):
        AuditLog.objects.filter(id=entry.id).delete()


@pytest.mark.django_db
def test_audit_log_api_restricted_to_partners() -> None:
    partner = User.objects.create_user(
        email="partner@firm.in",
        password="StrongPassword123!",
        full_name="Partner One",
        role=UserRole.PARTNER,
    )
    article = User.objects.create_user(
        email="article@firm.in",
        password="StrongPassword123!",
        full_name="Article One",
        role=UserRole.ARTICLE_ASSISTANT,
    )
    client_user = User.objects.create_user(
        email="client@acme.in",
        password="StrongPassword123!",
        full_name="Client One",
        role=UserRole.CLIENT_ADMIN,
    )
    log_audit_event(
        actor=partner,
        action="SENSITIVE_ACTION",
        target_type="Document",
        target_id=uuid.uuid4(),
    )

    api = APIClient()
    url = reverse("audit:audit-log-list")

    api.force_authenticate(user=client_user)
    assert api.get(url).status_code == 403

    api.force_authenticate(user=article)
    assert api.get(url).status_code == 403

    api.force_authenticate(user=partner)
    resp = api.get(url)
    assert resp.status_code == 200
    assert resp.data["count"] == 1
