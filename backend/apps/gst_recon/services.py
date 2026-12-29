"""Services for initiating GST reconciliation runs and exporting discrepancy reports."""
import csv
import io
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.db import transaction
from django.http import Http404
from openpyxl import Workbook
from rest_framework import status

from apps.accounts.models import User
from apps.audit.services import log_audit_event
from apps.clients.selectors import get_client_org_for_actor
from apps.core.exceptions import ApplicationError

from .models import GSTReconRun, ReconRunStatus
from .parsers import parse_register_input
from .selectors import get_recon_run_for_actor
from .tasks import run_gst_reconciliation


@transaction.atomic
def initiate_gst_recon_run(
    *,
    actor: User,
    client_org_id: str | UUID,
    period: str,
    tolerance_amount: Decimal = Decimal("2.00"),
    books_file_bytes: bytes | None = None,
    books_filename: str = "",
    books_rows: list[dict[str, Any]] | None = None,
    portal_file_bytes: bytes | None = None,
    portal_filename: str = "",
    portal_rows: list[dict[str, Any]] | None = None,
    ip_address: str | None = None,
) -> GSTReconRun:
    """Parse books/portal inputs, stage GSTReconRun, and dispatch to `ai_heavy` queue."""
    if not actor.is_ca_staff:
        raise ApplicationError(
            message="Only CA firm staff can trigger GST reconciliation runs.",
            code="PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    client_org = get_client_org_for_actor(user=actor, client_org_id=client_org_id)
    if client_org is None:
        raise Http404("Client organization not found.")

    parsed_books = parse_register_input(
        file_bytes=books_file_bytes,
        filename=books_filename,
        raw_rows=books_rows,
    )
    parsed_portal = parse_register_input(
        file_bytes=portal_file_bytes,
        filename=portal_filename,
        raw_rows=portal_rows,
    )

    if not parsed_books and not parsed_portal:
        raise ApplicationError(
            message="Provide books and/or portal data to start reconciliation.",
            code="EMPTY_RECON_INPUT",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    run = GSTReconRun.objects.create(
        client_org=client_org,
        initiated_by=actor,
        period=period.strip(),
        tolerance_amount=tolerance_amount,
        status=ReconRunStatus.PENDING,
        books_payload_json=parsed_books,
        portal_payload_json=parsed_portal,
    )

    log_audit_event(
        actor=actor,
        action="GST_RECON_INITIATED",
        target_type="GSTReconRun",
        target_id=run.id,
        client_org_id=client_org.id,
        ip_address=ip_address,
        diff_json={
            "period": run.period,
            "books_rows": len(parsed_books),
            "portal_rows": len(parsed_portal),
        },
    )

    run_uuid_str = str(run.id)
    transaction.on_commit(lambda: run_gst_reconciliation.delay(run_uuid_str))
    return run


def export_recon_discrepancies(
    *,
    actor: User,
    run_id: str | UUID,
    export_format: str = "csv",
    ip_address: str | None = None,
) -> tuple[bytes, str, str]:
    """Generate CSV or Excel discrepancy export for an authorized GSTReconRun."""
    run = get_recon_run_for_actor(user=actor, run_id=run_id)
    if run is None:
        raise Http404("Reconciliation run not found.")

    headers = [
        "Match Status",
        "Supplier GSTIN",
        "Books Invoice No",
        "Portal Invoice No",
        "Books Total Tax",
        "Portal Total Tax",
        "Books Grand Total",
        "Portal Grand Total",
        "Diff Details",
    ]

    rows: list[list[str]] = []
    for item in run.items.all():
        b = item.books_data_json or {}
        p = item.portal_data_json or {}
        gstin = b.get("supplier_gstin") or p.get("supplier_gstin") or ""
        rows.append(
            [
                item.match_status,
                gstin,
                b.get("invoice_no", ""),
                p.get("invoice_no", ""),
                str(b.get("total_tax", "0.00")),
                str(p.get("total_tax", "0.00")),
                str(b.get("grand_total", "0.00")),
                str(p.get("grand_total", "0.00")),
                str(item.diff_json),
            ]
        )

    log_audit_event(
        actor=actor,
        action="GST_RECON_EXPORTED",
        target_type="GSTReconRun",
        target_id=run.id,
        client_org_id=run.client_org_id,
        ip_address=ip_address,
        diff_json={"format": export_format, "row_count": len(rows)},
    )

    if export_format.lower() == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.title = "GST Discrepancies"
        ws.append(headers)
        for row in rows:
            ws.append(row)
        buf = io.BytesIO()
        wb.save(buf)
        return (
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            f"gst_recon_{run.period}.xlsx",
        )

    csv_buf = io.StringIO()
    writer = csv.writer(csv_buf)
    writer.writerow(headers)
    writer.writerows(rows)
    return csv_buf.getvalue().encode("utf-8"), "text/csv", f"gst_recon_{run.period}.csv"
