"""Tests for deterministic 4-pass GST reconciliation engine, Excel/CSV/JSON parsers, and IDOR."""
import io
import json

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from openpyxl import Workbook
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.clients.models import ClientOrganization, EntityType, StaffClientAssignment
from apps.gst_recon.models import GSTReconItem, ReconMatchStatus, ReconRunStatus


def _build_excel_bytes(rows: list[list[object]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@pytest.mark.django_db
def test_four_pass_waterfall_with_excel_csv_and_json_fixtures(
    django_capture_on_commit_callbacks,
) -> None:
    manager = User.objects.create_user(
        email="mgr@firm.in", password="Password123!", full_name="Manager", role=UserRole.MANAGER
    )
    unassigned_staff = User.objects.create_user(
        email="other@firm.in",
        password="Password123!",
        full_name="Other",
        role=UserRole.ARTICLE_ASSISTANT,
    )
    org = ClientOrganization.objects.create(name="Alpha Mfg", entity_type=EntityType.PVT_LTD)
    StaffClientAssignment.objects.create(client_org=org, staff_user=manager)

    # Purchase Register Excel with: exact match, tolerance+normalized match, value mismatch, missing in portal
    books_xlsx = _build_excel_bytes(
        [
            ["supplier_gstin", "invoice_no", "invoice_date", "taxable_value", "cgst", "sgst", "igst"],
            ["27AAACA1111A1Z5", "INV-100", "2026-04-05", "10000.00", "900.00", "900.00", "0.00"],
            ["27AAACB2222B1Z5", "FY26-27/0012", "2026-04-10", "5000.00", "451.00", "450.00", "0.00"],
            ["27AAACC3333C1Z5", "INV-300", "2026-04-12", "20000.00", "1800.00", "1800.00", "0.00"],
            ["27AAACD4444D1Z5", "INV-400", "2026-04-15", "3000.00", "270.00", "270.00", "0.00"],
        ]
    )

    # GSTR-2B Portal JSON with: exact, rounded/normalized, mismatched value, and missing in books
    portal_payload = {
        "data": {
            "docdata": {
                "b2b": [
                    {
                        "ctin": "27AAACA1111A1Z5",
                        "inv": [
                            {"inum": "INV-100", "idt": "2026-04-05", "txval": 10000, "camt": 900, "samt": 900, "iamt": 0}
                        ],
                    },
                    {
                        "ctin": "27AAACB2222B1Z5",
                        "inv": [
                            {"inum": "12", "idt": "2026-04-10", "txval": 5000, "camt": 450, "samt": 450, "iamt": 0}
                        ],
                    },
                    {
                        "ctin": "27AAACC3333C1Z5",
                        "inv": [
                            {"inum": "INV-300", "idt": "2026-04-12", "txval": 25000, "camt": 2250, "samt": 2250, "iamt": 0}
                        ],
                    },
                    {
                        "ctin": "27AAACE5555E1Z5",
                        "inv": [
                            {"inum": "INV-500", "idt": "2026-04-18", "txval": 7000, "camt": 630, "samt": 630, "iamt": 0}
                        ],
                    },
                ]
            }
        }
    }
    portal_json = json.dumps(portal_payload).encode("utf-8")

    api = APIClient()
    api.force_authenticate(user=manager)

    with django_capture_on_commit_callbacks(execute=True):
        start_resp = api.post(
            reverse("gst_recon:client-gst-recon-start", args=[org.id]),
            {
                "period": "2026-04",
                "tolerance_amount": "2.00",
                "books_file": SimpleUploadedFile("purchase_register.xlsx", books_xlsx),
                "portal_file": SimpleUploadedFile("gstr2b.json", portal_json),
            },
            format="multipart",
        )
    assert start_resp.status_code == 202
    run_id = start_resp.data["id"]

    detail_resp = api.get(reverse("gst_recon:gst-recon-run-detail", args=[run_id]))
    assert detail_resp.status_code == 200
    assert detail_resp.data["status"] == ReconRunStatus.COMPLETED

    counts = detail_resp.data["summary_json"]["counts"]
    assert counts[ReconMatchStatus.EXACT_MATCH] == 1
    assert counts[ReconMatchStatus.TOLERANCE_MATCH] == 1
    assert counts[ReconMatchStatus.VALUE_DATE_MISMATCH] == 1
    assert counts[ReconMatchStatus.MISSING_IN_PORTAL] == 1
    assert counts[ReconMatchStatus.MISSING_IN_BOOKS] == 1
    assert GSTReconItem.objects.filter(run_id=run_id).count() == 5

    # Export CSV and XLSX
    csv_resp = api.get(reverse("gst_recon:gst-recon-run-export", args=[run_id]) + "?export_format=csv")
    assert csv_resp.status_code == 200
    assert "attachment" in csv_resp["Content-Disposition"]
    assert b"MISSING_IN_PORTAL" in csv_resp.content

    xlsx_resp = api.get(reverse("gst_recon:gst-recon-run-export", args=[run_id]) + "?export_format=xlsx")
    assert xlsx_resp.status_code == 200
    assert xlsx_resp["Content-Disposition"].endswith('.xlsx"')
    assert AuditLog.objects.filter(action="GST_RECON_COMPLETED", target_id=run_id).exists()

    # Unassigned staff gets 404 on run and export (IDOR protection)
    api.force_authenticate(user=unassigned_staff)
    assert api.get(reverse("gst_recon:gst-recon-run-detail", args=[run_id])).status_code == 404
    assert api.get(reverse("gst_recon:gst-recon-run-export", args=[run_id])).status_code == 404
