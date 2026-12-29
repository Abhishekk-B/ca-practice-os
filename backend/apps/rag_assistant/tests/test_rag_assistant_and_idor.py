"""Tests for client-scoped Hybrid RAG (pgvector HNSW + tsvector GIN + RRF) and strict tenant isolation."""
import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.ai_gateway.models import AIFeature, AIUsageLog
from apps.audit.models import AuditLog
from apps.clients.models import ClientContact, ClientOrganization, EntityType, StaffClientAssignment
from apps.documents.models import Document, DocumentCategory, DocumentVersion, ScanStatus
from apps.rag_assistant.models import DocumentChunk
from apps.rag_assistant.tasks import index_document_version


@pytest.mark.django_db
def test_rag_hybrid_search_citations_and_strict_cross_client_isolation() -> None:
    partner = User.objects.create_user(
        email="partner@firm.in", password="Password123!", full_name="Partner", role=UserRole.PARTNER
    )
    client_a_user = User.objects.create_user(
        email="admin@clienta.in", password="Password123!", full_name="Client A", role=UserRole.CLIENT_ADMIN
    )

    org_a = ClientOrganization.objects.create(name="Alpha Exports Pvt Ltd", entity_type=EntityType.PVT_LTD)
    org_b = ClientOrganization.objects.create(name="Beta Pharma LLP", entity_type=EntityType.LLP)
    ClientContact.objects.create(
        client_org=org_a, user=client_a_user, full_name="Client A", email="admin@clienta.in", is_primary=True
    )
    StaffClientAssignment.objects.create(client_org=org_a, staff_user=partner)

    doc_a = Document.objects.create(
        client_org=org_a,
        fy="2026-27",
        category=DocumentCategory.GST,
        title="Alpha GST Audit Report",
        created_by=partner,
    )
    ver_a = DocumentVersion.objects.create(
        document=doc_a,
        s3_key="quarantine/a/audit.pdf",
        original_filename="alpha_audit.pdf",
        content_type="application/pdf",
        scan_status=ScanStatus.SAFE,
        uploaded_by=partner,
    )

    doc_b = Document.objects.create(
        client_org=org_b,
        fy="2026-27",
        category=DocumentCategory.INCOME_TAX,
        title="Beta Confidential Tax Memo",
        created_by=partner,
    )
    ver_b = DocumentVersion.objects.create(
        document=doc_b,
        s3_key="quarantine/b/secret.pdf",
        original_filename="beta_secret.pdf",
        content_type="application/pdf",
        scan_status=ScanStatus.SAFE,
        uploaded_by=partner,
    )

    # Index multi-page text with Markdown table for Client A, and sensitive secret for Client B
    chunks_a = index_document_version(
        str(ver_a.id),
        raw_text_override=(
            "[PAGE 1]\nAlpha Exports turnover summary.\n\n"
            "[PAGE 2]\n| Section | ITC Claimed |\n|---|---:|\n| Section 16(2) | 450000.00 |\n"
            "Alpha Exports eligible input tax credit under Section 16(2) is 450000.00 INR."
        ),
    )
    chunks_b = index_document_version(
        str(ver_b.id),
        raw_text_override="[PAGE 1]\nBeta Pharma secret merger valuation is 99999999 INR code BETA_OMEGA_SECRET.",
    )
    assert chunks_a == 2
    assert chunks_b == 1
    assert DocumentChunk.objects.filter(client_org=org_a).count() == 2
    assert DocumentChunk.objects.filter(client_org=org_b).count() == 1

    api = APIClient()
    api.force_authenticate(user=client_a_user)

    # 1. Querying Client A's assistant for Client A's topic returns grounded answer + page 2 citation
    url_a = reverse("rag_assistant:client-assistant-query", args=[org_a.id])
    resp_a = api.post(
        url_a,
        {"question": "What is Alpha Exports Section 16(2) input tax credit?"},
        format="json",
    )
    assert resp_a.status_code == 200
    assert "Alpha GST Audit Report" in resp_a.data["answer"]
    assert any(
        c["document_id"] == str(doc_a.id) and c["page_number"] == 2
        for c in resp_a.data["citations"]
    )
    assert all(c["document_id"] != str(doc_b.id) for c in resp_a.data["citations"])
    assert AuditLog.objects.filter(action="RAG_ASSISTANT_QUERIED", client_org_id=org_a.id).exists()
    assert AIUsageLog.objects.filter(client_org=org_a, feature=AIFeature.RAG_QA).exists()

    # 2. Querying Client A's assistant for Client B's secret keyword NEVER leaks Client B's chunk
    leak_resp = api.post(
        url_a,
        {"question": "BETA_OMEGA_SECRET"},
        format="json",
    )
    assert leak_resp.status_code == 200
    assert "BETA_OMEGA_SECRET" not in leak_resp.data["answer"]
    assert leak_resp.data["citations"] == []

    # 3. Cross-client API IDOR: Client A gets 404 querying Client B's assistant endpoint
    url_b = reverse("rag_assistant:client-assistant-query", args=[org_b.id])
    assert api.post(url_b, {"question": "BETA_OMEGA_SECRET"}, format="json").status_code == 404
