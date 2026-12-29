"""Role-scoped read selectors enforcing strict tenant/client isolation."""
from uuid import UUID

from django.db.models import QuerySet

from apps.accounts.models import User, UserRole

from .models import ClientContact, ClientGroup, ClientOrganization, StaffClientAssignment


def get_accessible_client_orgs(*, user: User) -> QuerySet[ClientOrganization]:
    """Return ClientOrganizations visible to the authenticated user based on RBAC role."""
    if not user or not user.is_authenticated or not user.is_active or user.is_deleted:
        return ClientOrganization.objects.none()

    base_qs = ClientOrganization.objects.select_related("group")

    if user.role in {UserRole.MANAGING_PARTNER, UserRole.PARTNER}:
        return base_qs

    if user.is_ca_staff:
        return base_qs.filter(
            staff_assignments__staff_user=user,
            staff_assignments__is_active=True,
            staff_assignments__is_deleted=False,
        ).distinct()

    if user.is_client_user:
        return base_qs.filter(
            contacts__user=user,
            contacts__is_deleted=False,
        ).distinct()

    return ClientOrganization.objects.none()


def get_client_org_for_actor(
    *,
    user: User,
    client_org_id: str | UUID,
) -> ClientOrganization | None:
    """Return a single ClientOrganization if the actor is authorized, else None."""
    return get_accessible_client_orgs(user=user).filter(id=client_org_id).first()


def get_accessible_client_groups(*, user: User) -> QuerySet[ClientGroup]:
    """Return ClientGroups visible to the actor."""
    if not user or not user.is_authenticated or not user.is_ca_staff:
        return ClientGroup.objects.none()
    if user.role in {UserRole.MANAGING_PARTNER, UserRole.PARTNER}:
        return ClientGroup.objects.select_related("primary_partner").all()
    accessible_org_ids = get_accessible_client_orgs(user=user).values_list("group_id", flat=True)
    return ClientGroup.objects.select_related("primary_partner").filter(id__in=accessible_org_ids)


def get_client_contacts_for_actor(
    *,
    user: User,
    client_org_id: str | UUID,
) -> QuerySet[ClientContact]:
    """Return contacts for a client organization only if actor can access it."""
    accessible_orgs = get_accessible_client_orgs(user=user).filter(id=client_org_id)
    return ClientContact.objects.select_related("client_org", "user").filter(
        client_org__in=accessible_orgs
    )


def get_staff_assignments_for_actor(
    *,
    user: User,
    client_org_id: str | UUID,
) -> QuerySet[StaffClientAssignment]:
    """Return staff assignments for a client organization (CA staff with access only)."""
    if not user or not user.is_authenticated or not user.is_ca_staff:
        return StaffClientAssignment.objects.none()
    accessible_orgs = get_accessible_client_orgs(user=user).filter(id=client_org_id)
    return StaffClientAssignment.objects.select_related("client_org", "staff_user").filter(
        client_org__in=accessible_orgs
    )
