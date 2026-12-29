"""Celery queue isolation & load test script (`ai_heavy` burst vs `notifications`).

Usage:
    backend/.venv/Scripts/python.exe scripts/load_test_celery.py
    backend/.venv/Scripts/python.exe scripts/load_test_celery.py --ai-jobs 30 --notify-jobs 15 --timeout 60
"""
from __future__ import annotations

import argparse
import os
import sys
import time
import uuid
from decimal import Decimal
from pathlib import Path


def _bootstrap_django() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    backend_dir = repo_root / "backend"
    if str(backend_dir) not in sys.path:
        sys.path.insert(0, str(backend_dir))

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
    os.environ["AI_PROVIDER"] = "mock"

    import django

    django.setup()


def _synthetic_books_and_portal(count: int = 25) -> tuple[list[dict], list[dict]]:
    from apps.gst_recon.parsers import normalize_staging_row

    books: list[dict] = []
    portal: list[dict] = []
    for idx in range(count):
        inv = f"INV-LT-{idx:04d}"
        row = normalize_staging_row(
            {
                "supplier_gstin": "27AAACA1234A1Z5",
                "supplier_name": f"LoadTest Vendor {idx}",
                "invoice_no": inv,
                "invoice_date": "2026-04-15",
                "taxable_value": "10000.00",
                "cgst": "900.00",
                "sgst": "900.00",
                "igst": "0.00",
                "grand_total": "11800.00",
            }
        )
        books.append(row)
        portal.append(dict(row))
    return books, portal


def run_load_test(
    *,
    ai_jobs: int,
    notify_jobs: int,
    timeout_seconds: float,
    max_notify_latency: float,
) -> int:
    from apps.accounts.models import User, UserRole
    from apps.clients.models import ClientOrganization, EntityType
    from apps.documents.models import Document, DocumentCategory, DocumentVersion, ScanStatus
    from apps.gst_recon.models import GSTReconRun, ReconRunStatus
    from apps.gst_recon.tasks import run_gst_reconciliation
    from apps.invoice_ai.models import ExtractedInvoice, ExtractionStatus
    from apps.invoice_ai.tasks import extract_invoice_task
    from apps.notifications.models import Notification, NotificationChannel, NotificationStatus
    from apps.notifications.tasks import dispatch_notification

    run_tag = uuid.uuid4().hex[:8]
    user = User.objects.create_user(
        email=f"loadtest-{run_tag}@capractice.local",
        password="LoadTest#Password2026!",
        full_name="Load Test Partner",
        role=UserRole.PARTNER,
    )
    client_org = ClientOrganization.objects.create(
        name=f"LoadTest Corp {run_tag}",
        entity_type=EntityType.PVT_LTD,
        pan="AAACL9999A",
    )
    doc = Document.objects.create(
        client_org=client_org,
        fy="2026-27",
        category=DocumentCategory.GST,
        title=f"LoadTest Invoice {run_tag}",
        created_by=user,
    )
    doc_version = DocumentVersion.objects.create(
        document=doc,
        s3_key=f"safe/loadtest/{run_tag}/inv.pdf",
        original_filename=f"loadtest_{run_tag}.pdf",
        content_type="application/pdf",
        file_size_bytes=2048,
        version_no=1,
        scan_status=ScanStatus.SAFE,
        uploaded_by=user,
    )

    books_rows, portal_rows = _synthetic_books_and_portal(25)
    recon_ids: list[uuid.UUID] = []
    invoice_ids: list[uuid.UUID] = []
    notify_ids: list[uuid.UUID] = []

    try:
        for i in range(ai_jobs):
            if i % 2 == 0:
                recon = GSTReconRun.objects.create(
                    client_org=client_org,
                    initiated_by=user,
                    period="04-2026",
                    tolerance_amount=Decimal("2.00"),
                    books_payload_json=books_rows,
                    portal_payload_json=portal_rows,
                )
                recon_ids.append(recon.id)
            else:
                inv = ExtractedInvoice.objects.create(
                    client_org=client_org,
                    document_version=doc_version,
                    status=ExtractionStatus.PROCESSING,
                )
                invoice_ids.append(inv.id)

        for i in range(notify_jobs):
            notif = Notification.objects.create(
                recipient=user,
                channel=NotificationChannel.IN_APP,
                template_key="LOAD_TEST_PING",
                title=f"Queue Isolation Probe {i + 1}",
                body="Verifying notifications queue is isolated from ai_heavy backlog.",
            )
            notify_ids.append(notif.id)

        print(
            f"[load_test_celery] Enqueuing {len(recon_ids)} gst_recon + "
            f"{len(invoice_ids)} invoice_ai tasks on 'ai_heavy', and "
            f"{len(notify_ids)} tasks on 'notifications'..."
        )

        t0 = time.perf_counter()
        for rid in recon_ids:
            run_gst_reconciliation.delay(str(rid))
        for iid in invoice_ids:
            extract_invoice_task.delay(str(iid))
        for nid in notify_ids:
            dispatch_notification.delay(str(nid))

        notify_done_at: float | None = None
        ai_done_at: float | None = None
        deadline = t0 + timeout_seconds

        while time.perf_counter() < deadline:
            if notify_done_at is None:
                sent_count = Notification.objects.filter(
                    id__in=notify_ids,
                    status=NotificationStatus.SENT,
                ).count()
                if sent_count == len(notify_ids):
                    notify_done_at = time.perf_counter() - t0

            if ai_done_at is None:
                recon_done = GSTReconRun.objects.filter(
                    id__in=recon_ids,
                    status=ReconRunStatus.COMPLETED,
                ).count()
                inv_done = ExtractedInvoice.objects.filter(
                    id__in=invoice_ids,
                    status__in=[
                        ExtractionStatus.READY,
                        ExtractionStatus.NEEDS_REVIEW,
                        ExtractionStatus.VERIFIED,
                    ],
                ).count()
                if recon_done == len(recon_ids) and inv_done == len(invoice_ids):
                    ai_done_at = time.perf_counter() - t0

            if notify_done_at is not None and ai_done_at is not None:
                break
            time.sleep(0.2)

        print(
            f"[load_test_celery] Results: notifications_latency_s="
            f"{notify_done_at if notify_done_at is not None else 'TIMEOUT'}, "
            f"ai_heavy_total_s={ai_done_at if ai_done_at is not None else 'TIMEOUT'}"
        )

        if notify_done_at is None:
            print("[load_test_celery] FAIL: notifications queue timed out.")
            return 1
        if ai_done_at is None:
            print("[load_test_celery] FAIL: ai_heavy queue timed out.")
            return 1
        if notify_done_at > max_notify_latency:
            print(
                f"[load_test_celery] FAIL: notifications latency {notify_done_at:.3f}s "
                f"exceeded max {max_notify_latency:.3f}s."
            )
            return 1

        print("[load_test_celery] PASS: notifications completed with low latency despite ai_heavy burst.")
        return 0
    finally:
        # Hard-delete synthetic load test records to keep dev DB clean
        Notification.objects.filter(id__in=notify_ids).hard_delete()
        ExtractedInvoice.objects.filter(id__in=invoice_ids).hard_delete()
        GSTReconRun.objects.filter(id__in=recon_ids).hard_delete()
        doc_version.delete()
        doc.delete()
        client_org.delete()
        user.delete()


def main() -> None:
    parser = argparse.ArgumentParser(description="Celery ai_heavy vs notifications isolation load test.")
    parser.add_argument("--ai-jobs", type=int, default=20, help="Number of ai_heavy jobs to enqueue.")
    parser.add_argument("--notify-jobs", type=int, default=10, help="Number of notifications jobs to enqueue.")
    parser.add_argument("--timeout", type=float, default=60.0, help="Max wait timeout in seconds.")
    parser.add_argument("--max-notify-latency", type=float, default=10.0, help="Allowed notification latency in seconds.")
    args = parser.parse_args()

    _bootstrap_django()
    sys.exit(
        run_load_test(
            ai_jobs=args.ai_jobs,
            notify_jobs=args.notify_jobs,
            timeout_seconds=args.timeout,
            max_notify_latency=args.max_notify_latency,
        )
    )


if __name__ == "__main__":
    main()
