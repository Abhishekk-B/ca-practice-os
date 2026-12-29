"""Tests for Client Portal dashboard scoping, external_status, and CLIENT_ACCOUNTANT billing block."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.billing.models import FeeInvoice, InvoiceStatus
from apps.clients.models import ClientContact, ClientOrganization, EntityType
from apps.compliance.models import ComplianceEvent, ComplianceFrequency, ComplianceTemplate
from apps.services.models import (
    ClientServiceSubscription,
    ServiceCatalog,
    ServiceCategory,
    ServiceFrequency,
)
from apps.tasks.models import ExternalTaskStatus, Task, TaskComment, TaskStatus


@pytest.mark.django_db
def test_portal_dashboard_scoping_and_role_isolation() -> None:
    partner = User.objects.create_user(
        email="partner@firm.in", password="Password123!", full_name="Partner", role=UserRole.PARTNER
    )
    client_admin = User.objects.create_user(
        email="admin@clienta.in", password="Password123!", full_name="Admin A", role=UserRole.CLIENT_ADMIN
    )
    client_accountant = User.objects.create_user(
        email="acc@clienta.in",
        password="Password123!",
        full_name="Acc A",
        role=UserRole.CLIENT_ACCOUNTANT,
    )

    org_a = ClientOrganization.objects.create(name="Client A Co", entity_type=EntityType.PVT_LTD)
    org_b = ClientOrganization.objects.create(name="Client B Co", entity_type=EntityType.PVT_LTD)
    ClientContact.objects.create(
        client_org=org_a, user=client_admin, full_name="Admin A", email="admin@clienta.in", is_primary=True
    )
    ClientContact.objects.create(
        client_org=org_a, user=client_accountant, full_name="Acc A", email="acc@clienta.in"
    )

    svc = ServiceCatalog.objects.create(
        name="GST Retainer", category=ServiceCategory.GST, frequency=ServiceFrequency.MONTHLY
    )
    ClientServiceSubscription.objects.create(client_org=org_a, service=svc, start_date=date.today())
    ClientServiceSubscription.objects.create(client_org=org_b, service=svc, start_date=date.today())

    tpl = ComplianceTemplate.objects.create(
        name="Monthly Return", service=svc, frequency=ComplianceFrequency.MONTHLY, default_due_day=20
    )
    ComplianceEvent.objects.create(
        client_org=org_a, template=tpl, fy="2026-27", period_key="2026-05", due_date=date.today() + timedelta(days=5)
    )
    ComplianceEvent.objects.create(
        client_org=org_b, template=tpl, fy="2026-27", period_key="2026-05", due_date=date.today() + timedelta(days=5)
    )

    task_a = Task.objects.create(
        client_org=org_a,
        title="Upload April Sales Register",
        status=TaskStatus.NOT_STARTED,
        external_status=ExternalTaskStatus.DOCUMENTS_PENDING,
    )
    Task.objects.create(
        client_org=org_b,
        title="Client B Secret Task",
        status=TaskStatus.UNDER_REVIEW,
        external_status=ExternalTaskStatus.IN_PROGRESS,
    )
    TaskComment.objects.create(task=task_a, author=partner, body="Internal partner note", is_internal=True)

    FeeInvoice.objects.create(
        client_org=org_a,
        invoice_no="INV-A-100",
        fy="2026-27",
        issue_date=date.today(),
        due_date=date.today() + timedelta(days=10),
        subtotal=Decimal("10000.00"),
        tax_amount=Decimal("1800.00"),
        total_amount=Decimal("11800.00"),
        status=InvoiceStatus.SENT,
    )
    FeeInvoice.objects.create(
        client_org=org_b,
        invoice_no="INV-B-999",
        fy="2026-27",
        issue_date=date.today(),
        due_date=date.today() + timedelta(days=10),
        subtotal=Decimal("50000.00"),
        tax_amount=Decimal("9000.00"),
        total_amount=Decimal("59000.00"),
        status=InvoiceStatus.SENT,
    )

    api = APIClient()
    url = reverse("portal:portal-dashboard")

    # CA Staff cannot access client portal endpoint
    api.force_authenticate(user=partner)
    assert api.get(url).status_code == 403

    # CLIENT_ADMIN gets Client A summary including unpaid invoice, external_status only on tasks
    api.force_authenticate(user=client_admin)
    admin_resp = api.get(url)
    assert admin_resp.status_code == 200
    assert [o["id"] for o in admin_resp.data["organizations"]] == [str(org_a.id)]
    assert admin_resp.data["active_services_count"] == 1
    assert admin_resp.data["pending_document_requests_count"] == 1
    assert admin_resp.data["upcoming_compliance_count"] == 1
    assert admin_resp.data["billing_accessible"] is True
    assert admin_resp.data["unpaid_invoices_count"] == 1
    assert admin_resp.data["unpaid_total"] == "11800.00"
    assert "status" not in admin_resp.data["tasks"][0]
    assert admin_resp.data["tasks"][0]["external_status"] == ExternalTaskStatus.DOCUMENTS_PENDING

    # CLIENT_ACCOUNTANT sees services/compliance/tasks but NO FeeInvoice data
    api.force_authenticate(user=client_accountant)
    acc_resp = api.get(url)
    assert acc_resp.status_code == 200
    assert acc_resp.data["active_services_count"] == 1
    assert acc_resp.data["billing_accessible"] is False
    assert acc_resp.data["unpaid_invoices_count"] == 0
    assert acc_resp.data["unpaid_total"] == "0.00"
    assert acc_resp.data["unpaid_invoices"] == []
