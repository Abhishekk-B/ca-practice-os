"""Tests for services catalog, client subscriptions, onboarding checklists, and IDOR isolation."""
import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.clients.models import ClientContact, ClientOrganization, EntityType, StaffClientAssignment
from apps.services.models import (
    ClientServiceSubscription,
    FeeType,
    OnboardingChecklistItem,
    ServiceCatalog,
    ServiceCategory,
    ServiceFrequency,
)


@pytest.mark.django_db
def test_subscribe_client_initializes_default_checklist_and_toggle() -> None:
    partner = User.objects.create_user(
        email="partner@firm.in", password="Password123!", full_name="Partner", role=UserRole.PARTNER
    )
    article = User.objects.create_user(
        email="article@firm.in",
        password="Password123!",
        full_name="Article",
        role=UserRole.ARTICLE_ASSISTANT,
    )
    org = ClientOrganization.objects.create(name="Alpha Pvt Ltd", entity_type=EntityType.PVT_LTD)
    StaffClientAssignment.objects.create(client_org=org, staff_user=article)

    service = ServiceCatalog.objects.create(
        name="GST Monthly Return Filing",
        category=ServiceCategory.GST,
        frequency=ServiceFrequency.MONTHLY,
        default_fee_type=FeeType.RETAINER,
        default_checklist_json=["Collect GSTIN certificate", "Verify portal login"],
    )

    api = APIClient()
    api.force_authenticate(user=article)

    # Article can subscribe assigned client and seed onboarding checklist items
    sub_resp = api.post(
        reverse("services:client-subscriptions", args=[org.id]),
        {"service_id": str(service.id)},
        format="json",
    )
    assert sub_resp.status_code == 201
    assert ClientServiceSubscription.objects.filter(client_org=org, service=service).exists()

    items = OnboardingChecklistItem.objects.filter(client_org=org)
    assert items.count() == 2
    assert set(items.values_list("title", flat=True)) == {
        "Collect GSTIN certificate",
        "Verify portal login",
    }

    # Toggle checklist item
    first_item = items.first()
    assert first_item is not None
    toggle_resp = api.post(
        reverse("services:checklist-item-toggle", args=[first_item.id]),
        {"is_completed": True},
        format="json",
    )
    assert toggle_resp.status_code == 200
    assert toggle_resp.data["is_completed"] is True
    assert AuditLog.objects.filter(action="ONBOARDING_CHECKLIST_UPDATED").exists()

    # Only Partner can create new catalog items
    assert api.post(
        reverse("services:service-catalog-list"),
        {"name": "ROC Annual", "category": "ROC_MCA", "frequency": "ANNUAL", "default_fee_type": "FIXED"},
        format="json",
    ).status_code == 403

    api.force_authenticate(user=partner)
    assert api.post(
        reverse("services:service-catalog-list"),
        {"name": "ROC Annual", "category": "ROC_MCA", "frequency": "ANNUAL", "default_fee_type": "FIXED"},
        format="json",
    ).status_code == 201


@pytest.mark.django_db
def test_services_idor_isolation() -> None:
    client_a = User.objects.create_user(
        email="a@clienta.in", password="Password123!", full_name="Client A", role=UserRole.CLIENT_ADMIN
    )
    unassigned_staff = User.objects.create_user(
        email="mgr@firm.in", password="Password123!", full_name="Mgr", role=UserRole.MANAGER
    )
    org_a = ClientOrganization.objects.create(name="Org A", entity_type=EntityType.PVT_LTD)
    org_b = ClientOrganization.objects.create(name="Org B", entity_type=EntityType.PVT_LTD)
    ClientContact.objects.create(
        client_org=org_a, user=client_a, full_name="A", email="a@clienta.in", is_primary=True
    )
    service = ServiceCatalog.objects.create(
        name="Audit", category=ServiceCategory.AUDIT, frequency=ServiceFrequency.ANNUAL
    )
    sub_b = ClientServiceSubscription.objects.create(
        client_org=org_b, service=service, start_date="2026-04-01"
    )
    item_b = OnboardingChecklistItem.objects.create(
        client_org=org_b, subscription=sub_b, title="Secret B Checklist"
    )

    api = APIClient()
    api.force_authenticate(user=client_a)
    assert api.get(reverse("services:subscription-list")).data["count"] == 0
    assert api.get(reverse("services:checklist-item-detail", args=[item_b.id])).status_code == 404

    api.force_authenticate(user=unassigned_staff)
    assert api.post(
        reverse("services:client-subscriptions", args=[org_b.id]),
        {"service_id": str(service.id)},
        format="json",
    ).status_code == 404
    assert api.post(
        reverse("services:checklist-item-toggle", args=[item_b.id]),
        {"is_completed": True},
        format="json",
    ).status_code == 404
