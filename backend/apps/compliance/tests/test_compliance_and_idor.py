"""Tests for rule-driven compliance generation, Partner date overrides, and IDOR isolation."""
from datetime import date

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.clients.models import ClientContact, ClientOrganization, EntityType, StaffClientAssignment
from apps.compliance.models import ComplianceEvent, ComplianceFrequency, ComplianceTemplate
from apps.compliance.tasks import generate_upcoming_compliance_events_task
from apps.services.models import (
    ClientServiceSubscription,
    ServiceCatalog,
    ServiceCategory,
    ServiceFrequency,
)


@pytest.mark.django_db
def test_idempotent_compliance_event_generation_from_db_templates() -> None:
    service = ServiceCatalog.objects.create(
        name="GST Retainer", category=ServiceCategory.GST, frequency=ServiceFrequency.MONTHLY
    )
    tpl = ComplianceTemplate.objects.create(
        name="Monthly Filing Template",
        service=service,
        applicable_entity_types=[EntityType.PVT_LTD],
        frequency=ComplianceFrequency.MONTHLY,
        default_due_day=20,
        lead_time_days=15,
    )

    pvt_org = ClientOrganization.objects.create(name="Pvt Co", entity_type=EntityType.PVT_LTD)
    llp_org = ClientOrganization.objects.create(name="LLP Co", entity_type=EntityType.LLP)
    ClientServiceSubscription.objects.create(client_org=pvt_org, service=service, start_date="2026-01-01")
    ClientServiceSubscription.objects.create(client_org=llp_org, service=service, start_date="2026-01-01")

    # Reference date 2026-05-10 -> due_date 2026-05-20 is within 15-day lead_time_days
    created_first = generate_upcoming_compliance_events_task("2026-05-10")
    assert created_first == 1
    assert ComplianceEvent.objects.filter(client_org=pvt_org, template=tpl, period_key="2026-05").exists()
    assert ComplianceEvent.objects.filter(client_org=llp_org).exists() is False

    # Re-running is strictly idempotent
    created_second = generate_upcoming_compliance_events_task("2026-05-10")
    assert created_second == 0


@pytest.mark.django_db
def test_partner_override_date_audit_and_idor_isolation() -> None:
    partner = User.objects.create_user(
        email="partner@firm.in", password="Password123!", full_name="Partner", role=UserRole.PARTNER
    )
    manager = User.objects.create_user(
        email="mgr@firm.in", password="Password123!", full_name="Manager", role=UserRole.MANAGER
    )
    client_a = User.objects.create_user(
        email="a@clienta.in", password="Password123!", full_name="Client A", role=UserRole.CLIENT_ADMIN
    )

    org_a = ClientOrganization.objects.create(name="Org A", entity_type=EntityType.PVT_LTD)
    org_b = ClientOrganization.objects.create(name="Org B", entity_type=EntityType.PVT_LTD)
    ClientContact.objects.create(
        client_org=org_a, user=client_a, full_name="A", email="a@clienta.in", is_primary=True
    )
    StaffClientAssignment.objects.create(client_org=org_b, staff_user=manager)

    service = ServiceCatalog.objects.create(
        name="Tax Filing", category=ServiceCategory.INCOME_TAX, frequency=ServiceFrequency.ANNUAL
    )
    tpl = ComplianceTemplate.objects.create(
        name="Annual Return Template",
        service=service,
        frequency=ComplianceFrequency.ANNUAL,
        default_due_day=30,
        lead_time_days=30,
    )
    event_b = ComplianceEvent.objects.create(
        client_org=org_b,
        template=tpl,
        fy="2025-26",
        period_key="2025-26",
        due_date=date(2026, 7, 30),
    )

    api = APIClient()

    # Client A gets 404 on Client B's compliance event
    api.force_authenticate(user=client_a)
    assert api.get(reverse("compliance:compliance-event-detail", args=[event_b.id])).status_code == 404

    # Manager cannot override date (403)
    api.force_authenticate(user=manager)
    assert api.post(
        reverse("compliance:compliance-event-override-date", args=[event_b.id]),
        {"override_date": "2026-08-15", "override_reason": "Extension"},
        format="json",
    ).status_code == 403

    # Partner overrides date -> 200 and logged to AuditLog
    api.force_authenticate(user=partner)
    resp = api.post(
        reverse("compliance:compliance-event-override-date", args=[event_b.id]),
        {"override_date": "2026-08-15", "override_reason": "Partner granted extension"},
        format="json",
    )
    assert resp.status_code == 200
    assert resp.data["override_date"] == "2026-08-15"
    assert resp.data["effective_due_date"] == "2026-08-15"
    assert AuditLog.objects.filter(
        action="COMPLIANCE_EVENT_DATE_OVERRIDDEN", target_id=str(event_b.id)
    ).exists()
