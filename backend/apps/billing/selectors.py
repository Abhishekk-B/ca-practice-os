"""Role-scoped selectors for FeeInvoices and PaymentRecords."""
from uuid import UUID

from django.db.models import QuerySet

from apps.accounts.models import User, UserRole
from apps.clients.selectors import get_accessible_client_orgs

from .models import FeeInvoice

BILLING_ADMIN_ROLES = frozenset(
    {UserRole.MANAGING_PARTNER, UserRole.PARTNER, UserRole.BILLING_ADMIN}
)


def get_accessible_invoices(*, user: User) -> QuerySet[FeeInvoice]:
    """
    Return FeeInvoices strictly scoped by RBAC role:
    - CLIENT_ACCOUNTANT & ARTICLE_ASSISTANT: denied (none)
    - CLIENT_ADMIN: only linked ClientOrganizations
    - MANAGING_PARTNER / PARTNER / BILLING_ADMIN: all firm invoices
    - MANAGER: only assigned ClientOrganizations
    """
    if not user or not user.is_authenticated or not user.is_active or user.is_deleted:
        return FeeInvoice.objects.none()

    if user.role in {UserRole.CLIENT_ACCOUNTANT, UserRole.ARTICLE_ASSISTANT}:
        return FeeInvoice.objects.none()

    base_qs = FeeInvoice.objects.select_related("client_org").prefetch_related("payments")

    if user.role in BILLING_ADMIN_ROLES:
        return base_qs

    accessible_orgs = get_accessible_client_orgs(user=user)
    return base_qs.filter(client_org__in=accessible_orgs)


def get_invoice_for_actor(*, user: User, invoice_id: str | UUID) -> FeeInvoice | None:
    """Return a single FeeInvoice only if actor is authorized to view it."""
    return get_accessible_invoices(user=user).filter(id=invoice_id).first()
