"""Business logic for 2-step document uploads, scan dispatch, and secure downloads."""
import base64
import binascii
from typing import Any
from uuid import UUID

from django.db import transaction
from django.db.models import Max
from django.http import Http404
from django.utils import timezone
from rest_framework import status

from apps.accounts.models import User
from apps.audit.services import log_audit_event
from apps.clients.selectors import get_client_org_for_actor
from apps.core.exceptions import ApplicationError

from .models import Document, DocumentCategory, DocumentVersion, ScanStatus
from .selectors import get_document_for_actor, get_document_version_for_actor
from .storage import (
    MAX_PRESIGNED_EXPIRY_SECONDS,
    build_quarantine_s3_key,
    generate_presigned_get_url,
    generate_presigned_put_url,
    validate_magic_bytes,
)
from .tasks import scan_document_version

ALLOWED_CONTENT_TYPES = frozenset(
    {
        "application/pdf",
        "image/png",
        "image/jpeg",
        "text/csv",
        "application/vnd.ms-excel",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/json",
    }
)


def _decode_header_bytes(file_header_b64: str) -> bytes:
    """Decode base64 leading file bytes or raise a clean 400 validation error."""
    cleaned = file_header_b64.strip()
    if not cleaned:
        return b""
    try:
        return base64.b64decode(cleaned, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ApplicationError(
            message="Invalid base64 encoding in file_header_b64.",
            code="INVALID_FILE_HEADER",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc


def _assert_valid_magic_bytes(*, file_header_b64: str, content_type: str) -> None:
    """Reject spoofed files or executable signatures when header bytes are supplied."""
    header_bytes = _decode_header_bytes(file_header_b64)
    is_valid, reason = validate_magic_bytes(file_bytes=header_bytes, content_type=content_type)
    if not is_valid:
        raise ApplicationError(
            message=reason,
            code="INVALID_FILE_MAGIC_BYTES",
            status_code=status.HTTP_400_BAD_REQUEST,
        )


@transaction.atomic
def request_upload_url(
    *,
    actor: User,
    client_org_id: str | UUID,
    fy: str,
    category: str,
    title: str,
    filename: str,
    content_type: str,
    file_size_bytes: int = 0,
    sha256_hash: str = "",
    document_id: UUID | None = None,
    file_header_b64: str = "",
    ip_address: str | None = None,
) -> dict[str, Any]:
    """Step 1: Authorize client_org access and issue a quarantine pre-signed PUT URL."""
    client_org = get_client_org_for_actor(user=actor, client_org_id=client_org_id)
    if client_org is None:
        raise Http404("Client organization not found.")

    if content_type not in ALLOWED_CONTENT_TYPES:
        raise ApplicationError(
            message=f"Unsupported content type '{content_type}'.",
            code="UNSUPPORTED_FILE_TYPE",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    _assert_valid_magic_bytes(file_header_b64=file_header_b64, content_type=content_type)

    if document_id is not None:
        document = Document.objects.filter(id=document_id, client_org=client_org).first()
        if document is None:
            raise Http404("Document not found.")
        max_ver = document.versions.aggregate(max_v=Max("version_no"))["max_v"] or 0
        next_version = max_ver + 1
    else:
        document = Document.objects.create(
            client_org=client_org,
            fy=fy.strip(),
            category=category or DocumentCategory.OTHER,
            title=title.strip(),
            created_by=actor,
        )
        next_version = 1

    s3_key = build_quarantine_s3_key(
        client_org_id=str(client_org.id),
        fy=document.fy,
        document_id=str(document.id),
        version_no=next_version,
        filename=filename,
    )

    version = DocumentVersion.objects.create(
        document=document,
        s3_key=s3_key,
        original_filename=filename.strip(),
        content_type=content_type,
        file_size_bytes=file_size_bytes,
        sha256_hash=sha256_hash.strip().lower(),
        version_no=next_version,
        scan_status=ScanStatus.PENDING,
        uploaded_by=actor,
    )

    upload_url = generate_presigned_put_url(
        s3_key=s3_key,
        content_type=content_type,
        expires_in=MAX_PRESIGNED_EXPIRY_SECONDS,
    )

    log_audit_event(
        actor=actor,
        action="DOCUMENT_UPLOAD_INITIATED",
        target_type="DocumentVersion",
        target_id=version.id,
        client_org_id=client_org.id,
        ip_address=ip_address,
        diff_json={
            "document_id": str(document.id),
            "version_no": version.version_no,
            "s3_key": s3_key,
        },
    )

    return {
        "document": document,
        "version": version,
        "upload_url": upload_url,
        "expires_in": MAX_PRESIGNED_EXPIRY_SECONDS,
    }


@transaction.atomic
def confirm_document_upload(
    *,
    actor: User,
    document_id: str | UUID,
    version_id: UUID | None = None,
    sha256_hash: str = "",
    file_header_b64: str = "",
    ip_address: str | None = None,
) -> DocumentVersion:
    """Step 2: Mark upload confirmed and enqueue async ClamAV scan on `default` queue."""
    version = get_document_version_for_actor(
        user=actor,
        document_id=document_id,
        version_id=version_id,
    )
    if version is None:
        raise Http404("Document not found.")

    _assert_valid_magic_bytes(
        file_header_b64=file_header_b64,
        content_type=version.content_type,
    )

    if sha256_hash:
        version.sha256_hash = sha256_hash.strip().lower()
    version.upload_confirmed_at = timezone.now()
    version.scan_status = ScanStatus.SCANNING
    version.save(update_fields=["sha256_hash", "upload_confirmed_at", "scan_status", "updated_at"])

    log_audit_event(
        actor=actor,
        action="DOCUMENT_UPLOAD_CONFIRMED",
        target_type="DocumentVersion",
        target_id=version.id,
        client_org_id=version.document.client_org_id,
        ip_address=ip_address,
        diff_json={"document_id": str(version.document_id), "version_no": version.version_no},
    )

    version_uuid_str = str(version.id)
    transaction.on_commit(lambda: scan_document_version.delay(version_uuid_str))
    return version


@transaction.atomic
def generate_download_url(
    *,
    actor: User,
    document_id: str | UUID,
    version_id: UUID | None = None,
    ip_address: str | None = None,
) -> dict[str, Any]:
    """Issue a 5-minute attachment download URL ONLY if scan_status == 'SAFE'."""
    version = get_document_version_for_actor(
        user=actor,
        document_id=document_id,
        version_id=version_id,
    )
    if version is None:
        raise Http404("Document not found.")

    if version.scan_status != ScanStatus.SAFE:
        raise ApplicationError(
            message=f"Document cannot be downloaded while scan status is '{version.scan_status}'.",
            code="DOCUMENT_NOT_SAFE",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    download_url = generate_presigned_get_url(
        s3_key=version.s3_key,
        filename=version.original_filename,
        expires_in=MAX_PRESIGNED_EXPIRY_SECONDS,
    )

    log_audit_event(
        actor=actor,
        action="DOCUMENT_DOWNLOADED",
        target_type="DocumentVersion",
        target_id=version.id,
        client_org_id=version.document.client_org_id,
        ip_address=ip_address,
        diff_json={
            "document_id": str(version.document_id),
            "version_no": version.version_no,
            "filename": version.original_filename,
        },
    )

    return {
        "document_id": str(version.document_id),
        "version_id": str(version.id),
        "download_url": download_url,
        "expires_in": MAX_PRESIGNED_EXPIRY_SECONDS,
    }


@transaction.atomic
def soft_delete_document(
    *,
    actor: User,
    document_id: str | UUID,
    ip_address: str | None = None,
) -> None:
    """Soft-delete a Document and its versions (CA staff with access only)."""
    if not actor.is_ca_staff:
        raise ApplicationError(
            message="Only CA firm staff can archive/delete documents.",
            code="PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    document = get_document_for_actor(user=actor, document_id=document_id)
    if document is None:
        raise Http404("Document not found.")

    document.versions.all().delete()
    document.delete()

    log_audit_event(
        actor=actor,
        action="DOCUMENT_SOFT_DELETED",
        target_type="Document",
        target_id=document.id,
        client_org_id=document.client_org_id,
        ip_address=ip_address,
        diff_json={"title": document.title, "fy": document.fy},
    )
