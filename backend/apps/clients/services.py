"""Business logic for Client CRM, prospects, contacts, and staff assignments."""
from typing import Any
from uuid import UUID

from django.db import transaction
from django.http import Http404
from rest_framework import status

from apps.accounts.models import User, UserRole
from apps.audit.services import log_audit_event
from apps.core.exceptions import ApplicationError

from .models import (
    ClientContact,
    ClientGroup,
    ClientOrganization,
    ClientStatus,
    EntityType,
    StaffClientAssignment,
)
from .selectors import get_client_org_for_actor


def _require_client_org(*, actor: User, client_org_id: str | UUID) -> ClientOrganization:
    """Resolve client_org within actor's scope or raise 404 to prevent IDOR enumeration."""
    client_org = get_client_org_for_actor(user=actor, client_org_id=client_org_id)
    if client_org is None:
        raise Http404("Client organization not found.")
    return client_org


@transaction.atomic
def create_prospect_inquiry(
    *,
    organization_name: str,
    contact_name: str,
    email: str,
    phone: str = "",
    entity_type: str = EntityType.OTHER,
    notes: str = "",
    ip_address: str | None = None,
) -> ClientOrganization:
    """Create a PROSPECT client record from an unauthenticated public inquiry."""
    prospect = ClientOrganization.objects.create(
        name=organization_name.strip(),
        entity_type=entity_type,
        status=ClientStatus.PROSPECT,
        email=email.strip().lower(),
        phone=phone.strip(),
        notes=notes.strip(),
    )
    ClientContact.objects.create(
        client_org=prospect,
        full_name=contact_name.strip(),
        email=email.strip().lower(),
        phone=phone.strip(),
        designation="Prospect Inquiry Contact",
        is_primary=True,
    )
    log_audit_event(
        actor=None,
        action="PROSPECT_INQUIRY_SUBMITTED",
        target_type="ClientOrganization",
        target_id=prospect.id,
        client_org_id=prospect.id,
        ip_address=ip_address,
        diff_json={
            "status": ClientStatus.PROSPECT,
            "organization_name": prospect.name,
            "entity_type": prospect.entity_type,
        },
    )
    return prospect


@transaction.atomic
def create_client_group(
    *,
    actor: User,
    name: str,
    primary_partner_id: UUID | None = None,
    notes: str = "",
    ip_address: str | None = None,
) -> ClientGroup:
    """Create a ClientGroup (Partners/Managing Partners only)."""
    if actor.role not in {UserRole.MANAGING_PARTNER, UserRole.PARTNER}:
        raise ApplicationError(
            message="Only Partners can create client groups.",
            code="PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    partner = None
    if primary_partner_id:
        partner = User.objects.filter(
            id=primary_partner_id,
            role__in=[UserRole.MANAGING_PARTNER, UserRole.PARTNER],
        ).first()
        if partner is None:
            raise ApplicationError(
                message="Selected primary partner was not found.",
                code="INVALID_PARTNER",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

    group = ClientGroup.objects.create(name=name.strip(), primary_partner=partner, notes=notes.strip())
    log_audit_event(
        actor=actor,
        action="CLIENT_GROUP_CREATED",
        target_type="ClientGroup",
        target_id=group.id,
        ip_address=ip_address,
        diff_json={"name": group.name},
    )
    return group


@transaction.atomic
def create_client_organization(
    *,
    actor: User,
    data: dict[str, Any],
    ip_address: str | None = None,
) -> ClientOrganization:
    """Create a ClientOrganization (Partners/Managing Partners only)."""
    if actor.role not in {UserRole.MANAGING_PARTNER, UserRole.PARTNER}:
        raise ApplicationError(
            message="Only Partners can create client organizations.",
            code="PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    group = None
    if data.get("group"):
        group = data["group"]

    client_org = ClientOrganization.objects.create(
        group=group,
        name=data["name"].strip(),
        entity_type=data.get("entity_type", EntityType.PVT_LTD),
        pan=data.get("pan", "").strip().upper(),
        gstin=data.get("gstin", "").strip().upper(),
        tan=data.get("tan", "").strip().upper(),
        cin=data.get("cin", "").strip().upper(),
        status=data.get("status", ClientStatus.ACTIVE),
        email=data.get("email", "").strip().lower(),
        phone=data.get("phone", "").strip(),
        notes=data.get("notes", "").strip(),
    )

    log_audit_event(
        actor=actor,
        action="CLIENT_ORG_CREATED",
        target_type="ClientOrganization",
        target_id=client_org.id,
        client_org_id=client_org.id,
        ip_address=ip_address,
        diff_json={"name": client_org.name, "status": client_org.status},
    )
    return client_org


@transaction.atomic
def update_client_organization(
    *,
    actor: User,
    client_org_id: str | UUID,
    data: dict[str, Any],
    ip_address: str | None = None,
) -> ClientOrganization:
    """Update a ClientOrganization after verifying actor permission on target client_org."""
    if not actor.is_ca_staff:
        raise ApplicationError(
            message="Only CA firm staff can update client organization records.",
            code="PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    client_org = _require_client_org(actor=actor, client_org_id=client_org_id)
    changes: dict[str, dict[str, Any]] = {}
    uppercase_fields = {"pan", "gstin", "tan", "cin"}

    for field, value in data.items():
        if value is None and field != "group":
            continue
        new_value = value.strip().upper() if (field in uppercase_fields and isinstance(value, str)) else value
        old_value = getattr(client_org, field)
        if old_value != new_value:
            changes[field] = {"from": str(old_value), "to": str(new_value)}
            setattr(client_org, field, new_value)

    if changes:
        client_org.save()
        log_audit_event(
            actor=actor,
            action="CLIENT_ORG_UPDATED",
            target_type="ClientOrganization",
            target_id=client_org.id,
            client_org_id=client_org.id,
            ip_address=ip_address,
            diff_json=changes,
        )
    return client_org


@transaction.atomic
def soft_delete_client_organization(
    *,
    actor: User,
    client_org_id: str | UUID,
    ip_address: str | None = None,
) -> None:
    """Soft-delete a ClientOrganization (Partners/Managing Partners only)."""
    if actor.role not in {UserRole.MANAGING_PARTNER, UserRole.PARTNER}:
        raise ApplicationError(
            message="Only Partners can archive/delete client organizations.",
            code="PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    client_org = _require_client_org(actor=actor, client_org_id=client_org_id)
    client_org.delete()
    log_audit_event(
        actor=actor,
        action="CLIENT_ORG_SOFT_DELETED",
        target_type="ClientOrganization",
        target_id=client_org.id,
        client_org_id=client_org.id,
        ip_address=ip_address,
        diff_json={"name": client_org.name},
    )


@transaction.atomic
def add_client_contact(
    *,
    actor: User,
    client_org_id: str | UUID,
    full_name: str,
    email: str,
    phone: str = "",
    designation: str = "",
    is_primary: bool = False,
    user_id: UUID | None = None,
    ip_address: str | None = None,
) -> ClientContact:
    """Attach a contact (optionally linked to a Client User) to an authorized client_org."""
    if not actor.is_ca_staff:
        raise ApplicationError(
            message="Only CA firm staff can manage client contacts.",
            code="PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    client_org = _require_client_org(actor=actor, client_org_id=client_org_id)
    linked_user = None
    if user_id is not None:
        linked_user = User.objects.filter(id=user_id).first()
        if linked_user is None or not linked_user.is_client_user:
            raise ApplicationError(
                message="Linked user must be an active client portal user.",
                code="INVALID_CLIENT_USER",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

    contact = ClientContact.objects.create(
        client_org=client_org,
        user=linked_user,
        full_name=full_name.strip(),
        email=email.strip().lower(),
        phone=phone.strip(),
        designation=designation.strip(),
        is_primary=is_primary,
    )
    log_audit_event(
        actor=actor,
        action="CLIENT_CONTACT_ADDED",
        target_type="ClientContact",
        target_id=contact.id,
        client_org_id=client_org.id,
        ip_address=ip_address,
        diff_json={"email": contact.email, "user_id": str(user_id) if user_id else None},
    )
    return contact


@transaction.atomic
def assign_staff_to_client(
    *,
    actor: User,
    client_org_id: str | UUID,
    staff_user_id: UUID,
    assignment_role: str = "ENGAGEMENT_STAFF",
    ip_address: str | None = None,
) -> StaffClientAssignment:
    """Assign a CA staff member to a client organization."""
    if actor.role not in {UserRole.MANAGING_PARTNER, UserRole.PARTNER, UserRole.MANAGER}:
        raise ApplicationError(
            message="Only Managers or Partners can assign staff to clients.",
            code="PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    client_org = _require_client_org(actor=actor, client_org_id=client_org_id)
    staff_user = User.objects.filter(id=staff_user_id).first()
    if staff_user is None or not staff_user.is_ca_staff:
        raise ApplicationError(
            message="Target user must be an active CA firm staff member.",
            code="INVALID_STAFF_USER",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    assignment, _created = StaffClientAssignment.objects.update_or_create(
        client_org=client_org,
        staff_user=staff_user,
        defaults={
            "assignment_role": assignment_role.strip() or "ENGAGEMENT_STAFF",
            "is_active": True,
        },
    )
    log_audit_event(
        actor=actor,
        action="STAFF_CLIENT_ASSIGNED",
        target_type="StaffClientAssignment",
        target_id=assignment.id,
        client_org_id=client_org.id,
        ip_address=ip_address,
        diff_json={
            "staff_user_id": str(staff_user.id),
            "assignment_role": assignment.assignment_role,
        },
    )
    return assignment
