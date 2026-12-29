"""Tests for invoice_ai OCR + Pydantic extraction, arithmetic/GSTIN failure flags, and HITL verify."""
from decimal import Decimal

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.ai_gateway.models import AIFeature, AIUsageLog
from apps.audit.models import AuditLog
from apps.clients.models import ClientOrganization, EntityType, StaffClientAssignment
from apps.documents.models import Document, DocumentCategory, DocumentVersion, ScanStatus
from apps.invoice_ai.models import ExtractedInvoice, ExtractionStatus


@pytest.mark.django_db
def test_invoice_extraction_ready_and_arithmetic_failure_needs_review(
    django_capture_on_commit_callbacks,
) -> None:
    manager = User.objects.create_user(
        email="mgr@firm.in", password="Password123!", full_name="Manager", role=UserRole.MANAGER
    )
    unassigned = User.objects.create_user(
        email="other@firm.in", password="Password123!", full_name="Other", role=UserRole.ARTICLE_ASSISTANT
    )
    org = ClientOrganization.objects.create(name="Alpha Co", entity_type=EntityType.PVT_LTD)
    StaffClientAssignment.objects.create(client_org=org, staff_user=manager)

    doc = Document.objects.create(
        client_org=org, fy="2026-27", category=DocumentCategory.GST, title="Vendor Invoices", created_by=manager
    )
    ver_pending = DocumentVersion.objects.create(
        document=doc,
        s3_key="quarantine/v0.pdf",
        original_filename="pending.pdf",
        content_type="application/pdf",
        version_no=1,
        scan_status=ScanStatus.PENDING,
        uploaded_by=manager,
    )
    ver_valid = DocumentVersion.objects.create(
        document=doc,
        s3_key="quarantine/v1.pdf",
        original_filename="valid_invoice.pdf",
        content_type="application/pdf",
        version_no=2,
        scan_status=ScanStatus.SAFE,
        uploaded_by=manager,
    )
    ver_bad_math = DocumentVersion.objects.create(
        document=doc,
        s3_key="quarantine/v2.pdf",
        original_filename="ARITHMETIC_MISMATCH_inv.pdf",
        content_type="application/pdf",
        version_no=3,
        scan_status=ScanStatus.SAFE,
        uploaded_by=manager,
    )

    api = APIClient()
    api.force_authenticate(user=manager)
    extract_url = reverse("invoice_ai:client-invoice-extract", args=[org.id])

    # Unscanned version rejected (409 DOCUMENT_NOT_SAFE)
    assert api.post(
        extract_url, {"document_version_id": str(ver_pending.id)}, format="json"
    ).status_code == 409

    # Valid extraction -> READY
    with django_capture_on_commit_callbacks(execute=True):
        ok_resp = api.post(
            extract_url, {"document_version_id": str(ver_valid.id)}, format="json"
        )
    assert ok_resp.status_code == 202
    ready_record = ExtractedInvoice.objects.get(id=ok_resp.data["id"])
    assert ready_record.status == ExtractionStatus.READY
    assert ready_record.grand_total == Decimal("11800.00")
    assert AIUsageLog.objects.filter(client_org=org, feature=AIFeature.INVOICE_OCR).count() >= 2

    # Arithmetic mismatch -> NEEDS_REVIEW with explicit validation_errors_json
    with django_capture_on_commit_callbacks(execute=True):
        bad_resp = api.post(
            extract_url, {"document_version_id": str(ver_bad_math.id)}, format="json"
        )
    assert bad_resp.status_code == 202
    review_record = ExtractedInvoice.objects.get(id=bad_resp.data["id"])
    assert review_record.status == ExtractionStatus.NEEDS_REVIEW
    assert any("Arithmetic mismatch" in msg for msg in review_record.validation_errors_json)

    # HITL verify fails if grand_total still mismatches
    verify_url = reverse("invoice_ai:extracted-invoice-verify", args=[review_record.id])
    assert api.patch(verify_url, {"grand_total": "12500.00"}, format="json").status_code == 400

    # HITL verify succeeds once corrected to 11800.00 and logs AuditLog
    verify_ok = api.patch(verify_url, {"grand_total": "11800.00"}, format="json")
    assert verify_ok.status_code == 200
    assert verify_ok.data["status"] == ExtractionStatus.VERIFIED
    assert verify_ok.data["is_verified"] is True
    assert AuditLog.objects.filter(
        action="INVOICE_EXTRACTION_VERIFIED", target_id=str(review_record.id)
    ).exists()

    # Unassigned staff gets 404 (IDOR protection)
    api.force_authenticate(user=unassigned)
    assert api.get(reverse("invoice_ai:extracted-invoice-detail", args=[review_record.id])).status_code == 404
