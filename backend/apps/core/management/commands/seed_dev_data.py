"""Idempotent Django management command to seed realistic Indian CA demo data."""
from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from django.conf import settings
from django.contrib.postgres.search import SearchVector
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User, UserRole
from apps.ai_gateway.adapters import MockAIProvider
from apps.ai_gateway.models import AIUsageLog
from apps.billing.models import (
    BillingType,
    FeeInvoice,
    InvoiceStatus,
    PaymentMode,
    PaymentRecord,
)
from apps.clients.models import (
    ClientContact,
    ClientGroup,
    ClientOrganization,
    ClientStatus,
    EntityType,
    StaffClientAssignment,
)
from apps.compliance.models import (
    ComplianceEvent,
    ComplianceEventStatus,
    ComplianceFrequency,
    ComplianceTemplate,
)
from apps.documents.models import (
    Document,
    DocumentCategory,
    DocumentStatus,
    DocumentVersion,
    ScanStatus,
)
from apps.gst_recon.models import GSTReconRun
from apps.invoice_ai.models import ExtractedInvoice
from apps.notifications.models import (
    Notification,
    NotificationChannel,
    NotificationStatus,
)
from apps.public_site.models import FirmProfile
from apps.rag_assistant.models import DocumentChunk
from apps.services.models import (
    ClientServiceSubscription,
    FeeType,
    OnboardingChecklistItem,
    ServiceCatalog,
    ServiceCategory,
    ServiceFrequency,
)
from apps.tasks.models import (
    EXTERNAL_STATUS_MAP,
    Task,
    TaskComment,
    TaskPriority,
    TaskStatus,
    TimeLog,
)

DEMO_PASSWORD = "Demo@1234"
DEMO_FIRM_NAME = "Kulkarni, Nair & Associates, Chartered Accountants"

STAFF_SEED = [
    ("mp@capracticeos.demo", "CA Rajesh Kulkarni", UserRole.MANAGING_PARTNER),
    ("partner@capracticeos.demo", "CA Meera Nair", UserRole.PARTNER),
    ("manager@capracticeos.demo", "Amit Deshmukh", UserRole.MANAGER),
    ("article@capracticeos.demo", "Priya Verma", UserRole.ARTICLE_ASSISTANT),
    ("billing@capracticeos.demo", "Suresh Iyer", UserRole.BILLING_ADMIN),
]

PORTAL_USER_SEED = [
    ("admin@vermaprecision.demo", "Rohan Verma", UserRole.CLIENT_ADMIN),
    ("accountant@vermaprecision.demo", "Neha Joshi", UserRole.CLIENT_ACCOUNTANT),
    ("admin@nexgen.demo", "Vikram Menon", UserRole.CLIENT_ADMIN),
]

DEMO_USER_EMAILS = [row[0] for row in STAFF_SEED + PORTAL_USER_SEED]
DEMO_GROUP_NAMES = ["Verma Manufacturing Group", "NexGen Tech Group"]
DEMO_ORG_NAMES = [
    "Verma Precision Pvt Ltd",
    "Verma Logistics LLP",
    "NexGen Cloud Solutions Pvt Ltd",
    "Aarav Retail Enterprises",
]
DEMO_SERVICE_NAMES = [
    "Monthly GST Retainer",
    "Statutory Audit",
    "Direct Tax Advisory",
    "TDS Compliance",
]
DEMO_TEMPLATE_NAMES = [
    "GSTR-1 & GSTR-3B Monthly Filing",
    "TDS Return Quarterly Statement (Form 24Q/26Q)",
    "Advance Tax Installment Review",
    "Statutory Financial Statement Audit Sign-off",
]
DEMO_INVOICE_NUMBERS = [
    "KNA/2026-27/001",
    "KNA/2026-27/002",
    "KNA/2026-27/003",
    "KNA/2026-27/004",
    "KNA/2026-27/005",
    "KNA/2026-27/006",
]


def _build_minimal_pdf_bytes(lines: list[str]) -> bytes:
    """Build a valid, self-contained 1-page %PDF-1.4 document without external deps."""
    escaped = [
        line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        for line in lines
    ]
    text_cmds = ["BT", "/F1 11 Tf", "50 760 Td", "16 TL"]
    for idx, line in enumerate(escaped):
        if idx == 0:
            text_cmds.append(f"({line}) Tj")
        else:
            text_cmds.append(f"T* ({line}) Tj")
    text_cmds.append("ET")
    stream_body = ("\n".join(text_cmds) + "\n").encode("latin-1")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        (
            f"5 0 obj\n<< /Length {len(stream_body)} >>\nstream\n".encode("ascii")
            + stream_body
            + b"endstream\nendobj\n"
        ),
    ]

    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for obj in objects:
        offsets.append(buf.tell())
        buf.write(obj)

    xref_offset = buf.tell()
    buf.write(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.write(
        (
            f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("ascii")
    )
    return buf.getvalue()


def _write_demo_fixtures(fixtures_dir: Path) -> Path:
    """Create ready-to-upload CSV, GSTR-2B JSON, and PDF fixtures in backend/demo_fixtures/."""
    fixtures_dir.mkdir(parents=True, exist_ok=True)

    # 1. Purchase Register CSV (8 books rows aligned with GSTR-2B JSON for 5 exact,
    #    1 tolerance match, 1 value mismatch, 1 missing in portal, + 2 missing in books = 10 recon rows)
    csv_rows = [
        ("27AAACB9876K1Z3", "Bharat Industrial Automation Pvt Ltd", "INV-VP-001", "2026-05-02", "15000.00", "1350.00", "1350.00", "0.00", "17700.00"),
        ("27AAACB9876K1Z3", "Bharat Industrial Automation Pvt Ltd", "INV-VP-002", "2026-05-05", "24000.00", "2160.00", "2160.00", "0.00", "28320.00"),
        ("29AAACN4321M1Z7", "CloudScale Infra India Pvt Ltd", "INV-VP-003", "2026-05-08", "40000.00", "0.00", "0.00", "7200.00", "47200.00"),
        ("29AAACN4321M1Z7", "CloudScale Infra India Pvt Ltd", "INV-VP-004", "2026-05-11", "12500.00", "0.00", "0.00", "2250.00", "14750.00"),
        ("27AADCS1122E1Z9", "Sahyadri Precision Tooling LLP", "INV-VP-005", "2026-05-14", "30000.00", "2700.00", "2700.00", "0.00", "35400.00"),
        # Pass 2 Tolerance match (FY prefix normalized + Rs 1.00 tax variance <= 2.00 tolerance)
        ("27AADCS1122E1Z9", "Sahyadri Precision Tooling LLP", "FY26-27/INV-VP-006", "2026-05-16", "10000.00", "900.00", "900.00", "0.00", "11800.00"),
        # Pass 3 Value Mismatch (Rs 2,360 variance > 2.00 tolerance)
        ("27AAACE7788P1Z1", "Eastern Alloys & Castings Ltd", "INV-VP-007", "2026-05-18", "20000.00", "1800.00", "1800.00", "0.00", "23600.00"),
        # Pass 4 Missing in Portal (books only)
        ("27AAACE7788P1Z1", "Eastern Alloys & Castings Ltd", "INV-VP-008", "2026-05-20", "18000.00", "1620.00", "1620.00", "0.00", "21240.00"),
    ]

    csv_path = fixtures_dir / "purchase_register_demo.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            [
                "supplier_gstin",
                "supplier_name",
                "invoice_no",
                "invoice_date",
                "taxable_value",
                "cgst",
                "sgst",
                "igst",
                "grand_total",
            ]
        )
        writer.writerows(csv_rows)

    # 2. GSTR-2B Portal JSON (standard GSTN data.docdata.b2b format)
    gstr2b_payload = {
        "gstin": "27AAACV4567D1Z2",
        "fp": "052026",
        "data": {
            "docdata": {
                "b2b": [
                    {
                        "ctin": "27AAACB9876K1Z3",
                        "trdnm": "Bharat Industrial Automation Pvt Ltd",
                        "inv": [
                            {"inum": "INV-VP-001", "idt": "2026-05-02", "txval": 15000.00, "camt": 1350.00, "samt": 1350.00, "iamt": 0.00, "val": 17700.00},
                            {"inum": "INV-VP-002", "idt": "2026-05-05", "txval": 24000.00, "camt": 2160.00, "samt": 2160.00, "iamt": 0.00, "val": 28320.00},
                        ],
                    },
                    {
                        "ctin": "29AAACN4321M1Z7",
                        "trdnm": "CloudScale Infra India Pvt Ltd",
                        "inv": [
                            {"inum": "INV-VP-003", "idt": "2026-05-08", "txval": 40000.00, "camt": 0.00, "samt": 0.00, "iamt": 7200.00, "val": 47200.00},
                            {"inum": "INV-VP-004", "idt": "2026-05-11", "txval": 12500.00, "camt": 0.00, "samt": 0.00, "iamt": 2250.00, "val": 14750.00},
                        ],
                    },
                    {
                        "ctin": "27AADCS1122E1Z9",
                        "trdnm": "Sahyadri Precision Tooling LLP",
                        "inv": [
                            {"inum": "INV-VP-005", "idt": "2026-05-14", "txval": 30000.00, "camt": 2700.00, "samt": 2700.00, "iamt": 0.00, "val": 35400.00},
                            # Tolerance match: stripped prefix INVVP006 and Rs 1.00 tax delta
                            {"inum": "INVVP006", "idt": "2026-05-16", "txval": 10000.00, "camt": 900.50, "samt": 900.50, "iamt": 0.00, "val": 11801.00},
                        ],
                    },
                    {
                        "ctin": "27AAACE7788P1Z1",
                        "trdnm": "Eastern Alloys & Castings Ltd",
                        "inv": [
                            # Value mismatch against Books INV-VP-007
                            {"inum": "INV-VP-007", "idt": "2026-05-18", "txval": 22000.00, "camt": 1980.00, "samt": 1980.00, "iamt": 0.00, "val": 25960.00},
                            # Missing in Books #1
                            {"inum": "INV-PORTAL-901", "idt": "2026-05-22", "txval": 8500.00, "camt": 765.00, "samt": 765.00, "iamt": 0.00, "val": 10030.00},
                        ],
                    },
                    {
                        "ctin": "27AAHCM5544L1Z6",
                        "trdnm": "Metro Industrial Lubricants",
                        "inv": [
                            # Missing in Books #2
                            {"inum": "INV-PORTAL-902", "idt": "2026-05-25", "txval": 6000.00, "camt": 540.00, "samt": 540.00, "iamt": 0.00, "val": 7080.00},
                        ],
                    },
                ]
            }
        },
    }
    json_path = fixtures_dir / "gstr2b_portal_demo.json"
    json_path.write_text(json.dumps(gstr2b_payload, indent=2), encoding="utf-8")

    # 3. Valid %PDF-1.4 Vendor Tax Invoice
    pdf_bytes = _build_minimal_pdf_bytes(
        [
            "TAX INVOICE (ORIGINAL FOR RECIPIENT)",
            "Vendor: Bharat Industrial Automation Pvt Ltd",
            "Vendor GSTIN: 27AAACB9876K1Z3",
            "Buyer: Verma Precision Pvt Ltd (GSTIN: 27AAACV4567D1Z2)",
            "Invoice No: BIA-2026-409",
            "Invoice Date: 2026-05-18",
            "Description: CNC Spindle Calibration & Tooling Service (SAC 998221)",
            "Taxable Value: INR 10000.00",
            "CGST @ 9%: INR 900.00",
            "SGST @ 9%: INR 900.00",
            "Grand Total: INR 11800.00",
        ]
    )
    pdf_path = fixtures_dir / "sample_vendor_invoice.pdf"
    pdf_path.write_bytes(pdf_bytes)

    return fixtures_dir


def _reset_demo_data() -> None:
    """Hard-delete only known demo records so reset is safe and re-seedable."""
    DocumentChunk.all_objects.filter(client_org__name__in=DEMO_ORG_NAMES).hard_delete()
    ExtractedInvoice.all_objects.filter(client_org__name__in=DEMO_ORG_NAMES).hard_delete()
    GSTReconRun.all_objects.filter(client_org__name__in=DEMO_ORG_NAMES).hard_delete()
    DocumentVersion.all_objects.filter(document__client_org__name__in=DEMO_ORG_NAMES).hard_delete()
    Document.all_objects.filter(client_org__name__in=DEMO_ORG_NAMES).hard_delete()
    PaymentRecord.all_objects.filter(invoice__invoice_no__in=DEMO_INVOICE_NUMBERS).hard_delete()
    FeeInvoice.all_objects.filter(invoice_no__in=DEMO_INVOICE_NUMBERS).hard_delete()
    TimeLog.all_objects.filter(task__client_org__name__in=DEMO_ORG_NAMES).hard_delete()
    TaskComment.all_objects.filter(task__client_org__name__in=DEMO_ORG_NAMES).hard_delete()
    Task.all_objects.filter(client_org__name__in=DEMO_ORG_NAMES).hard_delete()
    Notification.all_objects.filter(recipient__email__in=DEMO_USER_EMAILS).hard_delete()
    ComplianceEvent.all_objects.filter(client_org__name__in=DEMO_ORG_NAMES).hard_delete()
    ComplianceTemplate.all_objects.filter(name__in=DEMO_TEMPLATE_NAMES).hard_delete()
    OnboardingChecklistItem.all_objects.filter(client_org__name__in=DEMO_ORG_NAMES).hard_delete()
    ClientServiceSubscription.all_objects.filter(client_org__name__in=DEMO_ORG_NAMES).hard_delete()
    StaffClientAssignment.all_objects.filter(client_org__name__in=DEMO_ORG_NAMES).hard_delete()
    ClientContact.all_objects.filter(client_org__name__in=DEMO_ORG_NAMES).hard_delete()
    AIUsageLog.all_objects.filter(client_org__name__in=DEMO_ORG_NAMES).hard_delete()
    ClientOrganization.all_objects.filter(name__in=DEMO_ORG_NAMES).hard_delete()
    ClientGroup.all_objects.filter(name__in=DEMO_GROUP_NAMES).hard_delete()
    ServiceCatalog.all_objects.filter(name__in=DEMO_SERVICE_NAMES).hard_delete()
    FirmProfile.all_objects.filter(firm_name=DEMO_FIRM_NAME).hard_delete()
    User.all_objects.filter(email__in=DEMO_USER_EMAILS).hard_delete()


class Command(BaseCommand):
    help = "Seed idempotent Indian CA practice demo data across Public Site, Dashboard, and Client Portal."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Clear previously seeded demo records before re-seeding.",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="Allow running even when settings.DEBUG is False.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG and not options["force"]:
            raise CommandError(
                "Refusing to run seed_dev_data when DEBUG is False. Pass --force to override."
            )

        fixtures_dir = Path(settings.BASE_DIR) / "demo_fixtures"

        with transaction.atomic():
            if options["reset"]:
                _reset_demo_data()
                self.stdout.write(self.style.WARNING("Cleared previously seeded demo records."))

            # 0. Public Site FirmProfile
            FirmProfile.objects.update_or_create(
                firm_name=DEMO_FIRM_NAME,
                defaults={
                    "tagline": "Chartered Accountants | Audit, GST Advisory & Virtual CFO Services",
                    "about_summary": (
                        "Established in Mumbai and Bengaluru, Kulkarni, Nair & Associates supports "
                        "growth-stage manufacturing and technology enterprises across indirect tax, "
                        "statutory assurance, and cross-border compliance."
                    ),
                    "icai_registration_no": "124891W",
                    "icai_disclaimer": (
                        "As per the rules of the Institute of Chartered Accountants of India (ICAI), "
                        "this website is meant solely for informational purposes and not for "
                        "solicitation or advertisement."
                    ),
                    "practice_areas_json": [
                        {"title": "GST Compliance & Litigation", "description": "Monthly returns, GSTR-2B reconciliation, and departmental audits."},
                        {"title": "Statutory & Internal Audit", "description": "Companies Act statutory audits, ICFR, and management assurance."},
                        {"title": "Direct Tax & TDS Advisory", "description": "Corporate tax computation, withholding tax, and transfer pricing."},
                        {"title": "Virtual CFO & MIS", "description": "Monthly board reporting, working capital tracking, and ROC filings."},
                    ],
                    "office_cities_json": ["Mumbai", "Pune", "Bengaluru"],
                    "contact_email": "office@capracticeos.demo",
                    "contact_phone": "+91-22-4012-8800",
                    "is_published": True,
                },
            )

            # 1. Staff & Client Portal Users
            users: dict[str, User] = {}
            for email, full_name, role in STAFF_SEED + PORTAL_USER_SEED:
                user, _created = User.objects.update_or_create(
                    email=email,
                    defaults={
                        "full_name": full_name,
                        "role": role,
                        "mfa_enabled": False,
                        "is_active": True,
                    },
                )
                user.set_password(DEMO_PASSWORD)
                user.save(update_fields=["password"])
                users[email] = user

            mp_user = users["mp@capracticeos.demo"]
            partner_user = users["partner@capracticeos.demo"]
            manager_user = users["manager@capracticeos.demo"]
            article_user = users["article@capracticeos.demo"]
            billing_user = users["billing@capracticeos.demo"]

            # 2. ClientGroups, ClientOrganizations, ClientContacts & Staff Assignments
            verma_group, _ = ClientGroup.objects.update_or_create(
                name="Verma Manufacturing Group",
                defaults={
                    "primary_partner": mp_user,
                    "notes": "Precision engineering & logistics manufacturing group based in Pune/Mumbai.",
                },
            )
            nexgen_group, _ = ClientGroup.objects.update_or_create(
                name="NexGen Tech Group",
                defaults={
                    "primary_partner": partner_user,
                    "notes": "SaaS & cloud infrastructure clients in Bengaluru.",
                },
            )

            verma_precision, _ = ClientOrganization.objects.update_or_create(
                name="Verma Precision Pvt Ltd",
                defaults={
                    "group": verma_group,
                    "entity_type": EntityType.PVT_LTD,
                    "pan": "AAACV4567D",
                    "gstin": "27AAACV4567D1Z2",
                    "tan": "MUMV12345E",
                    "cin": "U28999MH2020PTC341234",
                    "status": ClientStatus.ACTIVE,
                    "email": "finance@vermaprecision.demo",
                    "phone": "+91-22-4980-1100",
                    "notes": "Flagship precision manufacturing entity.",
                },
            )
            verma_logistics, _ = ClientOrganization.objects.update_or_create(
                name="Verma Logistics LLP",
                defaults={
                    "group": verma_group,
                    "entity_type": EntityType.LLP,
                    "pan": "AABFV7890K",
                    "gstin": "27AABFV7890K1Z8",
                    "tan": "MUMV67890F",
                    "cin": "AAZ-4821",
                    "status": ClientStatus.ACTIVE,
                    "email": "accounts@vermalogistics.demo",
                    "phone": "+91-20-6712-4400",
                    "notes": "Freight & warehousing LLP.",
                },
            )
            nexgen_cloud, _ = ClientOrganization.objects.update_or_create(
                name="NexGen Cloud Solutions Pvt Ltd",
                defaults={
                    "group": nexgen_group,
                    "entity_type": EntityType.PVT_LTD,
                    "pan": "AAACN8912M",
                    "gstin": "29AAACN8912M1Z4",
                    "tan": "BLRN23456G",
                    "cin": "U72900KA2022PTC162345",
                    "status": ClientStatus.ACTIVE,
                    "email": "finance@nexgen.demo",
                    "phone": "+91-80-4120-7700",
                    "notes": "Cloud SaaS entity (unassigned to article@ for RBAC demo).",
                },
            )
            aarav_retail, _ = ClientOrganization.objects.update_or_create(
                name="Aarav Retail Enterprises",
                defaults={
                    "group": None,
                    "entity_type": EntityType.PROPRIETORSHIP,
                    "pan": "BJKPA5432N",
                    "gstin": "07BJKPA5432N1Z1",
                    "tan": "",
                    "cin": "",
                    "status": ClientStatus.PROSPECT,
                    "email": "aarav@retaildemo.in",
                    "phone": "+91-98110-54321",
                    "notes": "Inbound prospect evaluating GST & bookkeeping retainer.",
                },
            )

            ClientContact.objects.update_or_create(
                client_org=verma_precision,
                user=users["admin@vermaprecision.demo"],
                defaults={
                    "full_name": "Rohan Verma",
                    "email": "admin@vermaprecision.demo",
                    "phone": "+91-98201-11111",
                    "designation": "Director - Finance",
                    "is_primary": True,
                },
            )
            ClientContact.objects.update_or_create(
                client_org=verma_precision,
                user=users["accountant@vermaprecision.demo"],
                defaults={
                    "full_name": "Neha Joshi",
                    "email": "accountant@vermaprecision.demo",
                    "phone": "+91-98201-22222",
                    "designation": "Senior Accounts Executive",
                    "is_primary": False,
                },
            )
            ClientContact.objects.update_or_create(
                client_org=nexgen_cloud,
                user=users["admin@nexgen.demo"],
                defaults={
                    "full_name": "Vikram Menon",
                    "email": "admin@nexgen.demo",
                    "phone": "+91-98450-33333",
                    "designation": "VP Finance",
                    "is_primary": True,
                },
            )

            # Assign Manager & Article Assistant ONLY to Verma Precision & Verma Logistics
            for org in (verma_precision, verma_logistics):
                StaffClientAssignment.objects.update_or_create(
                    client_org=org,
                    staff_user=manager_user,
                    defaults={"assignment_role": "ENGAGEMENT_MANAGER", "is_active": True},
                )
                StaffClientAssignment.objects.update_or_create(
                    client_org=org,
                    staff_user=article_user,
                    defaults={"assignment_role": "ARTICLE_ASSISTANT", "is_active": True},
                )

            # 3. Services, Subscriptions & Onboarding Checklist
            service_defs = [
                (
                    "Monthly GST Retainer",
                    ServiceCategory.GST,
                    ServiceFrequency.MONTHLY,
                    FeeType.RETAINER,
                    ["Collect GST Portal credentials", "Verify HSN master", "Configure GSTR-2B recon template"],
                ),
                (
                    "Statutory Audit",
                    ServiceCategory.AUDIT,
                    ServiceFrequency.ANNUAL,
                    FeeType.MILESTONE,
                    ["Obtain signed Engagement Letter", "Collect Trial Balance & Fixed Asset Register", "Verify prior-year audit report"],
                ),
                (
                    "Direct Tax Advisory",
                    ServiceCategory.INCOME_TAX,
                    ServiceFrequency.QUARTERLY,
                    FeeType.RETAINER,
                    ["Collect previous ITR acknowledgements", "Review advance tax projections"],
                ),
                (
                    "TDS Compliance",
                    ServiceCategory.INCOME_TAX,
                    ServiceFrequency.QUARTERLY,
                    FeeType.RETAINER,
                    ["Verify TAN & TRACES login", "Map vendor 194C/194J sections"],
                ),
            ]
            services_map: dict[str, ServiceCatalog] = {}
            for name, category, freq, fee_type, checklist in service_defs:
                svc, _ = ServiceCatalog.objects.update_or_create(
                    name=name,
                    defaults={
                        "category": category,
                        "frequency": freq,
                        "default_fee_type": fee_type,
                        "default_checklist_json": checklist,
                        "description": f"{name} engagement workflow for Indian corporate & LLP clients.",
                        "is_active": True,
                    },
                )
                services_map[name] = svc

            today = timezone.localdate()
            sub_specs = [
                (verma_precision, "Monthly GST Retainer", 2),
                (verma_precision, "Statutory Audit", 1),
                (verma_precision, "TDS Compliance", 1),
                (verma_logistics, "Monthly GST Retainer", 2),
                (nexgen_cloud, "Direct Tax Advisory", 1),
            ]
            for org, svc_name, completed_count in sub_specs:
                svc = services_map[svc_name]
                sub, _ = ClientServiceSubscription.objects.update_or_create(
                    client_org=org,
                    service=svc,
                    defaults={"start_date": today - timedelta(days=90), "is_active": True},
                )
                for idx, item_title in enumerate(svc.default_checklist_json):
                    done = idx < completed_count
                    OnboardingChecklistItem.objects.update_or_create(
                        client_org=org,
                        title=item_title,
                        defaults={
                            "subscription": sub,
                            "is_completed": done,
                            "completed_by": manager_user if done else None,
                            "completed_at": timezone.now() - timedelta(days=15) if done else None,
                        },
                    )

            # 4. Compliance Templates & Events (FY 2026-27)
            tmpl_gst, _ = ComplianceTemplate.objects.update_or_create(
                name="GSTR-1 & GSTR-3B Monthly Filing",
                service=services_map["Monthly GST Retainer"],
                defaults={
                    "applicable_entity_types": [EntityType.PVT_LTD, EntityType.LLP],
                    "frequency": ComplianceFrequency.MONTHLY,
                    "default_due_day": 20,
                    "lead_time_days": 10,
                    "is_active": True,
                },
            )
            tmpl_tds, _ = ComplianceTemplate.objects.update_or_create(
                name="TDS Return Quarterly Statement (Form 24Q/26Q)",
                service=services_map["TDS Compliance"],
                defaults={
                    "applicable_entity_types": [EntityType.PVT_LTD, EntityType.LLP],
                    "frequency": ComplianceFrequency.QUARTERLY,
                    "default_due_day": 31,
                    "lead_time_days": 15,
                    "is_active": True,
                },
            )
            tmpl_tax, _ = ComplianceTemplate.objects.update_or_create(
                name="Advance Tax Installment Review",
                service=services_map["Direct Tax Advisory"],
                defaults={
                    "applicable_entity_types": [EntityType.PVT_LTD],
                    "frequency": ComplianceFrequency.QUARTERLY,
                    "default_due_day": 15,
                    "lead_time_days": 12,
                    "is_active": True,
                },
            )
            tmpl_audit, _ = ComplianceTemplate.objects.update_or_create(
                name="Statutory Financial Statement Audit Sign-off",
                service=services_map["Statutory Audit"],
                defaults={
                    "applicable_entity_types": [EntityType.PVT_LTD],
                    "frequency": ComplianceFrequency.ANNUAL,
                    "default_due_day": 30,
                    "lead_time_days": 30,
                    "is_active": True,
                },
            )

            ev_vp_gst_due, _ = ComplianceEvent.objects.update_or_create(
                client_org=verma_precision,
                template=tmpl_gst,
                period_key="2026-12",
                defaults={
                    "fy": "2026-27",
                    "due_date": today + timedelta(days=12),
                    "status": ComplianceEventStatus.IN_PROGRESS,
                },
            )
            ev_vp_gst_overdue, _ = ComplianceEvent.objects.update_or_create(
                client_org=verma_precision,
                template=tmpl_gst,
                period_key="2026-11",
                defaults={
                    "fy": "2026-27",
                    "due_date": today - timedelta(days=8),
                    "status": ComplianceEventStatus.OVERDUE,
                },
            )
            ev_vp_tds, _ = ComplianceEvent.objects.update_or_create(
                client_org=verma_precision,
                template=tmpl_tds,
                period_key="2026-Q3",
                defaults={
                    "fy": "2026-27",
                    "due_date": today + timedelta(days=25),
                    "status": ComplianceEventStatus.UPCOMING,
                },
            )
            ComplianceEvent.objects.update_or_create(
                client_org=verma_logistics,
                template=tmpl_gst,
                period_key="2026-12",
                defaults={
                    "fy": "2026-27",
                    "due_date": today + timedelta(days=14),
                    "status": ComplianceEventStatus.UPCOMING,
                },
            )
            ComplianceEvent.objects.update_or_create(
                client_org=nexgen_cloud,
                template=tmpl_tax,
                period_key="2026-Q3",
                defaults={
                    "fy": "2026-27",
                    "due_date": today + timedelta(days=18),
                    "status": ComplianceEventStatus.UPCOMING,
                },
            )
            ComplianceEvent.objects.update_or_create(
                client_org=verma_precision,
                template=tmpl_audit,
                period_key="FY2025-26",
                defaults={
                    "fy": "2025-26",
                    "due_date": today - timedelta(days=45),
                    "status": ComplianceEventStatus.COMPLETED,
                },
            )

            # 5. Maker-Checker Tasks (6 tasks across NOT_STARTED, IN_PROGRESS, UNDER_REVIEW, COMPLETED)
            task_specs = [
                (
                    verma_precision,
                    ev_vp_tds,
                    "Collect Q3 Vendor TDS Challan & Lower Deduction Certificates",
                    TaskStatus.NOT_STARTED,
                    TaskPriority.MEDIUM,
                    today + timedelta(days=14),
                    article_user,
                    manager_user,
                    None,
                ),
                (
                    verma_precision,
                    ev_vp_gst_due,
                    "Reconcile Dec GSTR-2B vs Purchase Register (Verma Precision)",
                    TaskStatus.IN_PROGRESS,
                    TaskPriority.HIGH,
                    today + timedelta(days=6),
                    article_user,
                    manager_user,
                    None,
                ),
                (
                    verma_precision,
                    ev_vp_gst_overdue,
                    "Review Nov GSTR-3B ITC Reversal Computation",
                    TaskStatus.UNDER_REVIEW,
                    TaskPriority.URGENT,
                    today - timedelta(days=2),
                    article_user,
                    partner_user,
                    None,
                ),
                (
                    verma_logistics,
                    None,
                    "Verify E-Way Bill Dispatch Log for Pune Warehouse",
                    TaskStatus.IN_PROGRESS,
                    TaskPriority.MEDIUM,
                    today + timedelta(days=9),
                    article_user,
                    manager_user,
                    None,
                ),
                (
                    nexgen_cloud,
                    None,
                    "Q3 Advance Tax Working & Transfer Pricing Check",
                    TaskStatus.UNDER_REVIEW,
                    TaskPriority.HIGH,
                    today + timedelta(days=11),
                    manager_user,
                    partner_user,
                    None,
                ),
                (
                    verma_precision,
                    None,
                    "FY 2025-26 Statutory Audit Engagement & Board Resolution Filing",
                    TaskStatus.COMPLETED,
                    TaskPriority.LOW,
                    today - timedelta(days=20),
                    article_user,
                    partner_user,
                    partner_user,
                ),
            ]

            seeded_tasks: list[Task] = []
            for org, ev, title, st, prio, due, assignee, reviewer, approver in task_specs:
                task, _ = Task.objects.update_or_create(
                    client_org=org,
                    title=title,
                    defaults={
                        "compliance_event": ev,
                        "description": f"Standard operating workflow for {title}.",
                        "assignee": assignee,
                        "reviewer": reviewer,
                        "approver": approver,
                        "status": st,
                        "external_status": EXTERNAL_STATUS_MAP[st],
                        "priority": prio,
                        "due_date": due,
                    },
                )
                seeded_tasks.append(task)

            # Internal + Client-visible TaskComments & TimeLogs
            TaskComment.objects.get_or_create(
                task=seeded_tasks[2],
                author=article_user,
                body="INTERNAL NOTE: Verify Rule 36(4) ineligible credit from Eastern Alloys before Partner sign-off.",
                defaults={"is_internal": True},
            )
            TaskComment.objects.get_or_create(
                task=seeded_tasks[2],
                author=manager_user,
                body="Please share the signed debit note copy for November so we can finalize GSTR-3B.",
                defaults={"is_internal": False},
            )
            TaskComment.objects.get_or_create(
                task=seeded_tasks[1],
                author=partner_user,
                body="INTERNAL NOTE: Escalate variance above INR 2.00 to supplier reconciliation sheet.",
                defaults={"is_internal": True},
            )
            TaskComment.objects.get_or_create(
                task=seeded_tasks[1],
                author=manager_user,
                body="Your December Purchase Register has been queued for GSTR-2B reconciliation.",
                defaults={"is_internal": False},
            )

            TimeLog.objects.get_or_create(
                task=seeded_tasks[1],
                user=article_user,
                logged_date=today - timedelta(days=1),
                notes="Prepared purchase register normalization and vendor GSTIN check",
                defaults={"minutes": 95},
            )
            TimeLog.objects.get_or_create(
                task=seeded_tasks[2],
                user=article_user,
                logged_date=today - timedelta(days=2),
                notes="Computed ITC eligibility schedule for November",
                defaults={"minutes": 120},
            )
            TimeLog.objects.get_or_create(
                task=seeded_tasks[5],
                user=partner_user,
                logged_date=today - timedelta(days=22),
                notes="Final Partner review of statutory audit deliverables",
                defaults={"minutes": 60},
            )

            # Unread Notifications for staff & client users
            notif_specs = [
                (
                    partner_user,
                    "TASK_UNDER_REVIEW",
                    "Task awaiting Partner review",
                    "Review Nov GSTR-3B ITC Reversal Computation is ready for sign-off.",
                    {"task_id": str(seeded_tasks[2].id)},
                ),
                (
                    article_user,
                    "TASK_ASSIGNED",
                    "New task assigned: Dec GSTR-2B Recon",
                    "Reconcile Dec GSTR-2B vs Purchase Register (Verma Precision) is assigned to you.",
                    {"task_id": str(seeded_tasks[1].id)},
                ),
                (
                    manager_user,
                    "COMPLIANCE_OVERDUE",
                    "Overdue Compliance Alert",
                    "Verma Precision Pvt Ltd has an overdue GSTR-1 & GSTR-3B event (2026-11).",
                    {"client_org_id": str(verma_precision.id)},
                ),
                (
                    users["admin@vermaprecision.demo"],
                    "CLIENT_DOCUMENT_REQUEST",
                    "Document requested for Nov GSTR-3B",
                    "Please upload the signed debit note copy in the Client Portal.",
                    {"task_id": str(seeded_tasks[2].id)},
                ),
            ]
            for recipient, tmpl_key, n_title, n_body, payload in notif_specs:
                Notification.objects.update_or_create(
                    recipient=recipient,
                    template_key=tmpl_key,
                    title=n_title,
                    defaults={
                        "channel": NotificationChannel.IN_APP,
                        "body": n_body,
                        "is_read": False,
                        "status": NotificationStatus.SENT,
                        "sent_at": timezone.now(),
                        "payload_json": payload,
                    },
                )

            # 6. Document Vault & Pre-Indexed RAG Chunks for Verma Precision Pvt Ltd
            doc_specs = [
                (
                    "FY 2025-26 Engagement Letter.pdf",
                    DocumentCategory.AGREEMENT,
                    "2025-26",
                    [
                        (
                            1,
                            "Engagement Scope: Kulkarni, Nair & Associates is appointed as Statutory Auditor "
                            "and GST Retainer advisor for Verma Precision Pvt Ltd (CIN U28999MH2020PTC341234) "
                            "for FY 2025-26. Agreed annual statutory audit fee is INR 1,20,000 plus 18% GST, "
                            "payable in two equal milestones with 10% TDS under Section 194J.",
                        ),
                        (
                            2,
                            "Confidentiality & Record Retention Clause: All working papers, GST audit trails, "
                            "and signed financial statements shall be retained for 8 assessment years per ICAI "
                            "auditing standards and Section 36 of the CGST Act.",
                        ),
                    ],
                ),
                (
                    "Vendor Supply Agreement.pdf",
                    DocumentCategory.AGREEMENT,
                    "2026-27",
                    [
                        (
                            1,
                            "Master Supply Agreement between Verma Precision Pvt Ltd and Bharat Industrial "
                            "Automation Pvt Ltd (GSTIN 27AAACB9876K1Z3). Payment terms are Net 30 days from "
                            "receipt of valid tax invoice and delivery challan at the Chakan Pune plant.",
                        ),
                        (
                            2,
                            "GST Indemnification & Section 16(2)(aa) Compliance: Supplier warrants timely "
                            "upload of all B2B tax invoices in GSTR-1 so Input Tax Credit reflects in Verma "
                            "Precision's GSTR-2B. Any ITC disallowance due to supplier non-filing shall be "
                            "recovered against pending retention balances along with applicable interest.",
                        ),
                    ],
                ),
                (
                    "Q3 Purchase Invoice Batch.pdf",
                    DocumentCategory.GST,
                    "2026-27",
                    [
                        (
                            1,
                            "Q3 Purchase Invoice Register Summary for Verma Precision Pvt Ltd: Total taxable "
                            "purchases of INR 1,59,500.00 across Bharat Industrial Automation, CloudScale Infra, "
                            "Sahyadri Precision Tooling, and Eastern Alloys. Eligible Input Tax Credit under "
                            "Section 16(2) verified for GSTR-2B invoices total INR 24,570.00.",
                        ),
                        (
                            2,
                            "Discrepancy Exception Note: Invoice INV-VP-008 from Eastern Alloys & Castings Ltd "
                            "(taxable INR 18,000.00, CGST 1,620.00, SGST 1,620.00) is missing from GSTR-2B "
                            "portal export and held from provisional ITC claim pending supplier GSTR-1 amendment.",
                        ),
                    ],
                ),
            ]

            mock_provider = MockAIProvider()
            for idx, (filename, category, fy, pages) in enumerate(doc_specs, start=1):
                doc, _ = Document.objects.update_or_create(
                    client_org=verma_precision,
                    fy=fy,
                    title=filename,
                    defaults={
                        "category": category,
                        "status": DocumentStatus.ACTIVE,
                        "created_by": partner_user,
                    },
                )
                raw_digest = hashlib.sha256(filename.encode("utf-8")).hexdigest()
                version, _ = DocumentVersion.objects.update_or_create(
                    s3_key=f"safe/demo/verma-precision/{fy}/{idx}_{filename.replace(' ', '_')}",
                    defaults={
                        "document": doc,
                        "original_filename": filename,
                        "content_type": "application/pdf",
                        "file_size_bytes": 48200 + idx * 1024,
                        "sha256_hash": raw_digest,
                        "version_no": 1,
                        "scan_status": ScanStatus.SAFE,
                        "scanned_at": timezone.now() - timedelta(days=5),
                        "uploaded_by": partner_user,
                        "upload_confirmed_at": timezone.now() - timedelta(days=5),
                    },
                )

                embeddings = mock_provider.embed_texts(texts=[text for _p, text in pages]).vectors
                for chunk_idx, ((page_no, content), emb) in enumerate(zip(pages, embeddings)):
                    chunk, _ = DocumentChunk.objects.update_or_create(
                        document_version=version,
                        page_number=page_no,
                        chunk_index=chunk_idx,
                        defaults={
                            "client_org": verma_precision,
                            "content": content,
                            "embedding": emb,
                        },
                    )
                    DocumentChunk.objects.filter(id=chunk.id).update(
                        search_vector=SearchVector("content", config="english")
                    )

            # 7. FeeInvoices & PaymentRecords (covering DRAFT, SENT, PARTIALLY_PAID, PAID, OVERDUE
            #    and populating Current, 1-30d, 31-60d, and 60+d Receivables Aging KPIs)
            invoice_specs = [
                (
                    "KNA/2026-27/001",
                    verma_precision,
                    BillingType.MILESTONE,
                    "2026-27",
                    today - timedelta(days=95),
                    today - timedelta(days=65),  # 60+ days overdue
                    Decimal("30000.00"),
                    Decimal("5400.00"),
                    Decimal("35400.00"),
                    InvoiceStatus.OVERDUE,
                    "998221",
                    [{"description": "Statutory Audit Milestone 1", "sac": "998221", "amount": "30000.00"}],
                ),
                (
                    "KNA/2026-27/002",
                    verma_logistics,
                    BillingType.RETAINER,
                    "2026-27",
                    today - timedelta(days=70),
                    today - timedelta(days=40),  # 31-60 days overdue
                    Decimal("20000.00"),
                    Decimal("3600.00"),
                    Decimal("23600.00"),
                    InvoiceStatus.OVERDUE,
                    "998231",
                    [{"description": "Monthly GST & E-Way Bill Retainer", "sac": "998231", "amount": "20000.00"}],
                ),
                (
                    "KNA/2026-27/003",
                    verma_precision,
                    BillingType.RETAINER,
                    "2026-27",
                    today - timedelta(days=40),
                    today - timedelta(days=15),  # 1-30 days overdue (PARTIALLY_PAID w/ TDS)
                    Decimal("25000.00"),
                    Decimal("4500.00"),
                    Decimal("29500.00"),
                    InvoiceStatus.PARTIALLY_PAID,
                    "998231",
                    [{"description": "GST Retainer & GSTR-2B Reconciliation", "sac": "998231", "amount": "25000.00"}],
                ),
                (
                    "KNA/2026-27/004",
                    nexgen_cloud,
                    BillingType.RETAINER,
                    "2026-27",
                    today - timedelta(days=5),
                    today + timedelta(days=15),  # Current (SENT)
                    Decimal("40000.00"),
                    Decimal("7200.00"),
                    Decimal("47200.00"),
                    InvoiceStatus.SENT,
                    "998232",
                    [{"description": "Direct Tax & Transfer Pricing Advisory", "sac": "998232", "amount": "40000.00"}],
                ),
                (
                    "KNA/2026-27/005",
                    verma_precision,
                    BillingType.MILESTONE,
                    "2026-27",
                    today - timedelta(days=60),
                    today - timedelta(days=30),  # PAID (settled with 10% TDS under 194J)
                    Decimal("50000.00"),
                    Decimal("9000.00"),
                    Decimal("59000.00"),
                    InvoiceStatus.PAID,
                    "998221",
                    [{"description": "FY 2025-26 Tax Audit Report Sign-off", "sac": "998221", "amount": "50000.00"}],
                ),
                (
                    "KNA/2026-27/006",
                    verma_logistics,
                    BillingType.RETAINER,
                    "2026-27",
                    today,
                    today + timedelta(days=30),  # DRAFT
                    Decimal("15000.00"),
                    Decimal("2700.00"),
                    Decimal("17700.00"),
                    InvoiceStatus.DRAFT,
                    "998231",
                    [{"description": "Q4 TDS Return & Form 16A Generation", "sac": "998231", "amount": "15000.00"}],
                ),
            ]

            invoices_by_no: dict[str, FeeInvoice] = {}
            for (
                inv_no,
                org,
                b_type,
                fy,
                issue_dt,
                due_dt,
                sub_amt,
                tax_amt,
                tot_amt,
                inv_status,
                sac,
                line_items,
            ) in invoice_specs:
                inv, _ = FeeInvoice.objects.update_or_create(
                    invoice_no=inv_no,
                    defaults={
                        "client_org": org,
                        "billing_type": b_type,
                        "fy": fy,
                        "issue_date": issue_dt,
                        "due_date": due_dt,
                        "subtotal": sub_amt,
                        "tax_amount": tax_amt,
                        "total_amount": tot_amt,
                        "status": inv_status,
                        "sac_code": sac,
                        "line_items_json": line_items,
                        "sent_at": None if inv_status == InvoiceStatus.DRAFT else timezone.now() - timedelta(days=10),
                    },
                )
                invoices_by_no[inv_no] = inv

            # PaymentRecords demonstrating partial payment + 10% Section 194J TDS
            PaymentRecord.objects.update_or_create(
                invoice=invoices_by_no["KNA/2026-27/003"],
                reference_no="UTR-DEMO-PARTIAL-003",
                defaults={
                    "amount_received": Decimal("12500.00"),
                    "tds_deducted": Decimal("2500.00"),  # 10% TDS on Rs 25,000 professional fee
                    "payment_mode": PaymentMode.NEFT_RTGS,
                    "paid_at": timezone.now() - timedelta(days=5),
                    "recorded_by": billing_user,
                    "notes": "Part settlement received with 10% u/s 194J TDS deducted.",
                },
            )
            PaymentRecord.objects.update_or_create(
                invoice=invoices_by_no["KNA/2026-27/005"],
                reference_no="UTR-DEMO-FULL-005",
                defaults={
                    "amount_received": Decimal("54000.00"),
                    "tds_deducted": Decimal("5000.00"),  # 10% TDS on Rs 50,000 base fee
                    "payment_mode": PaymentMode.NEFT_RTGS,
                    "paid_at": timezone.now() - timedelta(days=25),
                    "recorded_by": billing_user,
                    "notes": "Full settlement including Rs 5,000 TDS u/s 194J.",
                },
            )

            # 8. Write Demo Upload Fixtures
            _write_demo_fixtures(fixtures_dir)

        # Print Summary Table
        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("Seeded CA PracticeOS Demo Data Successfully!"))
        self.stdout.write("=" * 84)
        self.stdout.write(f"{'Email':<32} {'Role':<22} {'Name':<22} {'Password'}")
        self.stdout.write("-" * 84)
        for email, full_name, role in STAFF_SEED + PORTAL_USER_SEED:
            self.stdout.write(f"{email:<32} {role:<22} {full_name:<22} {DEMO_PASSWORD}")
        self.stdout.write("=" * 84)
        self.stdout.write(f"Demo upload fixtures directory: {fixtures_dir.resolve()}")
        self.stdout.write(
            "  - purchase_register_demo.csv\n"
            "  - gstr2b_portal_demo.json\n"
            "  - sample_vendor_invoice.pdf"
        )
        self.stdout.write("")
