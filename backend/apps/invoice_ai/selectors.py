"""Role-scoped selectors for ExtractedInvoice."""
from uuid import UUID

from django.db.models import QuerySet

from apps.accounts.models import User
from apps.clients.selectors import get_accessible_client_orgs

from .models import ExtractedInvoice


def get_accessible_extracted_invoices(*, user: User) -> QuerySet[ExtractedInvoice]:
    """Return ExtractedInvoices scoped strictly to accessible ClientOrganizations."""
    if not user or not user.is_authenticated or not user.is_ca_staff:
        return ExtractedInvoice.objects.none()
    accessible_orgs = get_accessible_client_orgs(user=user)
    return ExtractedInvoice.objects.select_related(
        "client_org", "document_version", "document_version__document", "verified_by"
    ).filter(client_org__in=accessible_orgs)


def get_extracted_invoice_for_actor(
    *, user: User, extracted_id: str | UUID
) -> ExtractedInvoice | None:
    """Return an ExtractedInvoice only if actor has access to its client_org."""
    return get_accessible_extracted_invoices(user=user).filter(id=extracted_id).first()
