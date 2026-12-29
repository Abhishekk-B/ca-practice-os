"""Tests for model-agnostic ai_gateway adapters and role-scoped AIUsageLog telemetry."""
from decimal import Decimal

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.ai_gateway.adapters import EMBEDDING_DIMENSIONS, MockAIProvider
from apps.ai_gateway.models import AIFeature, AIUsageLog
from apps.ai_gateway.services import log_ai_usage
from apps.clients.models import ClientOrganization, EntityType, StaffClientAssignment


@pytest.mark.django_db
def test_mock_ai_provider_and_usage_log_scoping() -> None:
    provider = MockAIProvider()
    emb = provider.embed_texts(texts=["GSTR-3B reconciliation summary"])
    assert len(emb.vectors) == 1
    assert len(emb.vectors[0]) == EMBEDDING_DIMENSIONS

    partner = User.objects.create_user(
        email="partner@firm.in", password="Password123!", full_name="Partner", role=UserRole.PARTNER
    )
    unassigned_staff = User.objects.create_user(
        email="article@firm.in",
        password="Password123!",
        full_name="Article",
        role=UserRole.ARTICLE_ASSISTANT,
    )
    client_user = User.objects.create_user(
        email="client@acme.in", password="Password123!", full_name="Client", role=UserRole.CLIENT_ADMIN
    )

    org_a = ClientOrganization.objects.create(name="Org A", entity_type=EntityType.PVT_LTD)
    org_b = ClientOrganization.objects.create(name="Org B", entity_type=EntityType.PVT_LTD)
    StaffClientAssignment.objects.create(client_org=org_b, staff_user=unassigned_staff)

    log_ai_usage(
        client_org=org_a,
        feature=AIFeature.INVOICE_OCR,
        provider="mock",
        model_name="mock-llm-v1",
        input_tokens=150,
        output_tokens=75,
        latency_ms=42,
        estimated_cost_inr=Decimal("0.00"),
    )

    api = APIClient()
    url = reverse("ai_gateway:ai-usage-log-list")

    api.force_authenticate(user=client_user)
    assert api.get(url).status_code == 403

    api.force_authenticate(user=unassigned_staff)
    assert api.get(url).data["count"] == 0

    api.force_authenticate(user=partner)
    resp = api.get(url)
    assert resp.status_code == 200
    assert resp.data["count"] == 1
    assert AIUsageLog.objects.count() == 1
