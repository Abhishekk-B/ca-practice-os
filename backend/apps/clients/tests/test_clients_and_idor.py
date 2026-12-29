"""Unit and IDOR isolation tests for ClientOrganization, contacts, and staff assignments."""
import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.clients.models import ClientContact, ClientOrganization, EntityType, StaffClientAssignment


@pytest.mark.django_db
def test_client_idor_isolation_returns_404_across_tenants() -> None:
    partner = User.objects.create_user(
        email="partner@firm.in", password="Password123!", full_name="Partner", role=UserRole.PARTNER
    )
    client_a_user = User.objects.create_user(
        email="admin@clienta.in", password="Password123!", full_name="Client A", role=UserRole.CLIENT_ADMIN
    )
    client_b_user = User.objects.create_user(
        email="admin@clientb.in", password="Password123!", full_name="Client B", role=UserRole.CLIENT_ADMIN
    )

    org_a = ClientOrganization.objects.create(
        name="Alpha Tech Pvt Ltd", entity_type=EntityType.PVT_LTD, pan="AAACA1111A"
    )
    org_b = ClientOrganization.objects.create(
        name="Beta Foods LLP", entity_type=EntityType.LLP, pan="AABCB2222B"
    )
    ClientContact.objects.create(
        client_org=org_a, user=client_a_user, full_name="Client A", email="admin@clienta.in", is_primary=True
    )
    ClientContact.objects.create(
        client_org=org_b, user=client_b_user, full_name="Client B", email="admin@clientb.in", is_primary=True
    )

    api = APIClient()
    api.force_authenticate(user=client_a_user)

    # List returns ONLY org_a
    list_resp = api.get(reverse("clients:client-organization-list"))
    assert list_resp.status_code == 200
    assert [row["id"] for row in list_resp.data["results"]] == [str(org_a.id)]

    # Accessing org_b returns 404 (not 403/200) to prevent IDOR enumeration
    detail_b = api.get(reverse("clients:client-organization-detail", args=[org_b.id]))
    assert detail_b.status_code == 404

    # Client user cannot mutate even org_a or create new client orgs
    assert api.patch(
        reverse("clients:client-organization-detail", args=[org_a.id]),
        {"name": "Hacked"},
        format="json",
    ).status_code == 403
    assert api.post(
        reverse("clients:client-organization-list"),
        {"name": "Rogue Client"},
        format="json",
    ).status_code == 403

    # Partner can see both
    api.force_authenticate(user=partner)
    partner_list = api.get(reverse("clients:client-organization-list"))
    assert partner_list.status_code == 200
    assert partner_list.data["count"] == 2


@pytest.mark.django_db
def test_staff_assignment_scoping_and_soft_delete_audit() -> None:
    partner = User.objects.create_user(
        email="partner@firm.in", password="Password123!", full_name="Partner", role=UserRole.PARTNER
    )
    article = User.objects.create_user(
        email="article@firm.in",
        password="Password123!",
        full_name="Article",
        role=UserRole.ARTICLE_ASSISTANT,
    )

    api = APIClient()
    api.force_authenticate(user=partner)

    # Partner creates org via API (logs audit event)
    create_resp = api.post(
        reverse("clients:client-organization-list"),
        {
            "name": "Gamma Retail Pvt Ltd",
            "entity_type": "PVT_LTD",
            "pan": "aaacg3333c",
            "gstin": "27AAACG3333C1Z5",
        },
        format="json",
    )
    assert create_resp.status_code == 201
    org_id = create_resp.data["id"]
    assert create_resp.data["pan"] == "AAACG3333C"
    assert AuditLog.objects.filter(action="CLIENT_ORG_CREATED", target_id=org_id).exists()

    # Unassigned article assistant gets 404
    api.force_authenticate(user=article)
    assert api.get(reverse("clients:client-organization-detail", args=[org_id])).status_code == 404

    # Partner assigns article assistant
    api.force_authenticate(user=partner)
    assign_resp = api.post(
        reverse("clients:client-assignments", args=[org_id]),
        {"staff_user_id": str(article.id), "assignment_role": "PREPARER"},
        format="json",
    )
    assert assign_resp.status_code == 201
    assert StaffClientAssignment.objects.filter(client_org_id=org_id, staff_user=article).exists()

    # Now assigned article assistant can read org
    api.force_authenticate(user=article)
    assert api.get(reverse("clients:client-organization-detail", args=[org_id])).status_code == 200

    # Article cannot soft-delete org
    assert api.delete(reverse("clients:client-organization-detail", args=[org_id])).status_code == 403

    # Partner soft-deletes org and audit log records it
    api.force_authenticate(user=partner)
    del_resp = api.delete(reverse("clients:client-organization-detail", args=[org_id]))
    assert del_resp.status_code == 204
    assert ClientOrganization.objects.filter(id=org_id).exists() is False
    assert ClientOrganization.all_objects.filter(id=org_id, is_deleted=True).exists() is True
    assert AuditLog.objects.filter(action="CLIENT_ORG_SOFT_DELETED", target_id=org_id).exists()
