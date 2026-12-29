"""Services for initiating async invoice extraction and HITL verification."""
from typing import Any
from uuid import UUID

from django.db import transaction
from django.http import Http404
from django.utils import timezone
from rest_framework import status

from apps.accounts.models import User
from apps.audit.services import log_audit_event
from apps.clients.selectors import get_client_org_for_actor
from apps.core.exceptions import ApplicationError
from apps.documents.models import DocumentVersion, ScanStatus

from .models import ExtractedInvoice, ExtractionStatus
from .selectors import get_extracted_invoice_for_actor
from .tasks import extract_invoice_task
from .validators import validate_extracted_invoice


@transaction.atomic
def initiate_invoice_extraction(
    *,
    actor: User,
    client_org_id: str | UUID,
    document_version_id: UUID,
    ip_address: str | None = None,
) -> ExtractedInvoice:
    """Verify client_org + SAFE scan status, create ExtractedInvoice, and queue on `ai_heavy`."""
    if not actor.is_ca_staff:
        raise ApplicationError(
            message="Only CA firm staff can trigger invoice extraction.",
            code="PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    client_org = get_client_org_for_actor(user=actor, client_org_id=client_org_id)
    if client_org is None:
        raise Http404("Client organization not found.")

    version = (
        DocumentVersion.objects.select_related("document")
        .filter(id=document_version_id, document__client_org=client_org)
        .first()
    )
    if version is None:
        raise Http404("Document version not found.")

    if version.scan_status != ScanStatus.SAFE:
        raise ApplicationError(
            message=f"Document version must pass security scan before extraction (current: {version.scan_status}).",
            code="DOCUMENT_NOT_SAFE",
            status_code=status.HTTP_409_CONFLICT,
        )

    extracted = ExtractedInvoice.objects.create(
        client_org=client_org,
        document_version=version,
        status=ExtractionStatus.PROCESSING,
    )

    log_audit_event(
        actor=actor,
        action="INVOICE_EXTRACTION_INITIATED",
        target_type="ExtractedInvoice",
        target_id=extracted.id,
        client_org_id=client_org.id,
        ip_address=ip_address,
        diff_json={"document_version_id": str(version.id)},
    )

    extracted_uuid_str = str(extracted.id)
    transaction.on_commit(lambda: extract_invoice_task.delay(extracted_uuid_str))
    return extracted


@transaction.atomic
def verify_extracted_invoice(
    *,
    actor: User,
    extracted_id: str | UUID,
    data: dict[str, Any],
    ip_address: str | None = None,
) -> ExtractedInvoice:
    """HITL verification: apply human corrections, enforce GSTIN + Decimal math, and log to AuditLog."""
    if not actor.is_ca_staff:
        raise ApplicationError(
            message="Only CA firm staff can verify extracted invoices.",
            code="PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    extracted = get_extracted_invoice_for_actor(user=actor, extracted_id=extracted_id)
    if extracted is None:
        raise Http404("Extracted invoice not found.")

    for field in (
        "vendor_name",
        "vendor_gstin",
        "invoice_no",
        "invoice_date",
        "taxable_value",
        "cgst",
        "sgst",
        "igst",
        "grand_total",
        "line_items_json",
    ):
        if field in data:
            val = data[field]
            if field == "vendor_gstin" and isinstance(val, str):
                val = val.strip().upper()
            setattr(extracted, field, val)

    validation_errors = validate_extracted_invoice(
        vendor_gstin=extracted.vendor_gstin,
        taxable_value=extracted.taxable_value,
        cgst=extracted.cgst,
        sgst=extracted.sgst,
        igst=extracted.igst,
        grand_total=extracted.grand_total,
        confidence_scores=None,
        check_confidence=False,
    )
    if validation_errors:
        raise ApplicationError(
            message="Cannot verify invoice until validation errors are resolved.",
            code="INVOICE_VALIDATION_FAILED",
            status_code=status.HTTP_400_BAD_REQUEST,
            field_errors={"validation_errors": validation_errors},
        )

    extracted.validation_errors_json = []
    extracted.is_verified = True
    extracted.verified_by = actor
    extracted.verified_at = timezone.now()
    extracted.status = ExtractionStatus.VERIFIED
    extracted.save()

    log_audit_event(
        actor=actor,
        action="INVOICE_EXTRACTION_VERIFIED",
        target_type="ExtractedInvoice",
        target_id=extracted.id,
        client_org_id=extracted.client_org_id,
        ip_address=ip_address,
        diff_json={
            "invoice_no": extracted.invoice_no,
            "vendor_gstin": extracted.vendor_gstin,
            "grand_total": str(extracted.grand_total),
        },
    )
    return extracted
