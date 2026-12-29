"""Role-scoped read selectors for compliance templates and events."""
from uuid import UUID

from django.db.models import QuerySet

from apps.accounts.models import User
from apps.clients.selectors import get_accessible_client_orgs

from .models import ComplianceEvent, ComplianceTemplate


def get_compliance_templates(*, user: User) -> QuerySet[ComplianceTemplate]:
    """Return active ComplianceTemplates for authenticated CA staff."""
    if not user or not user.is_authenticated or not user.is_ca_staff:
        return ComplianceTemplate.objects.none()
    return ComplianceTemplate.objects.select_related("service").filter(is_active=True)


def get_accessible_compliance_events(*, user: User) -> QuerySet[ComplianceEvent]:
    """Return ComplianceEvents strictly scoped to accessible client_orgs."""
    accessible_orgs = get_accessible_client_orgs(user=user)
    return ComplianceEvent.objects.select_related(
        "client_org", "template", "template__service"
    ).filter(client_org__in=accessible_orgs)


def get_compliance_event_for_actor(
    *, user: User, event_id: str | UUID
) -> ComplianceEvent | None:
    """Return a ComplianceEvent only if actor has access to its client_org."""
    return get_accessible_compliance_events(user=user).filter(id=event_id).first()
