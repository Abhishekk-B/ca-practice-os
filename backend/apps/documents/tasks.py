"""Idempotent Celery tasks for asynchronous ClamAV scanning."""
import logging

from celery import shared_task
from django.db import transaction
from django.utils import timezone

from apps.audit.services import log_audit_event

from .models import DocumentVersion, ScanStatus

logger = logging.getLogger(__name__)


@shared_task(queue="default", bind=True, max_retries=3)
def scan_document_version(self, version_id: str) -> str:
    """
    Async ClamAV virus & magic-byte scan stub executed on the `default` queue.
    Accepts UUID string only per architecture rules.
    """
    version = (
        DocumentVersion.objects.select_related("document", "document__client_org", "uploaded_by")
        .filter(id=version_id)
        .first()
    )
    if version is None:
        logger.warning("scan_document_version skipped; missing version_id=%s", version_id)
        return "MISSING"

    # Stubbed ClamAV verdict: treat EICAR test markers as INFECTED, otherwise SAFE.
    is_eicar = (
        version.original_filename.lower().startswith("eicar")
        or version.sha256_hash.upper() == "EICAR"
    )
    verdict = ScanStatus.INFECTED if is_eicar else ScanStatus.SAFE

    version.scan_status = verdict
    version.scanned_at = timezone.now()
    version.save(update_fields=["scan_status", "scanned_at", "updated_at"])

    log_audit_event(
        actor=version.uploaded_by,
        action="DOCUMENT_SCAN_COMPLETED",
        target_type="DocumentVersion",
        target_id=version.id,
        client_org_id=version.document.client_org_id,
        diff_json={
            "document_id": str(version.document_id),
            "version_no": version.version_no,
            "scan_status": verdict,
        },
    )

    if verdict == ScanStatus.SAFE:
        from apps.rag_assistant.tasks import index_document_version

        version_uuid_str = str(version.id)
        transaction.on_commit(lambda: index_document_version.delay(version_uuid_str))

    return verdict
