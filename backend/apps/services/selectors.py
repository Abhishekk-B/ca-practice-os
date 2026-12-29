"""Role-scoped read selectors for services, subscriptions, and onboarding checklists."""
from uuid import UUID

from django.db.models import QuerySet

from apps.accounts.models import User
from apps.clients.selectors import get_accessible_client_orgs

from .models import ClientServiceSubscription, OnboardingChecklistItem, ServiceCatalog


def get_service_catalog(*, user: User) -> QuerySet[ServiceCatalog]:
    """Return active service catalog entries for authenticated users."""
    if not user or not user.is_authenticated:
        return ServiceCatalog.objects.none()
    return ServiceCatalog.objects.filter(is_active=True)


def get_accessible_subscriptions(*, user: User) -> QuerySet[ClientServiceSubscription]:
    """Return ClientServiceSubscriptions strictly scoped to accessible client_orgs."""
    accessible_orgs = get_accessible_client_orgs(user=user)
    return ClientServiceSubscription.objects.select_related("client_org", "service").filter(
        client_org__in=accessible_orgs
    )


def get_accessible_checklist_items(*, user: User) -> QuerySet[OnboardingChecklistItem]:
    """Return OnboardingChecklistItems strictly scoped to accessible client_orgs."""
    accessible_orgs = get_accessible_client_orgs(user=user)
    return OnboardingChecklistItem.objects.select_related(
        "client_org", "subscription", "subscription__service", "completed_by"
    ).filter(client_org__in=accessible_orgs)


def get_checklist_item_for_actor(
    *, user: User, item_id: str | UUID
) -> OnboardingChecklistItem | None:
    """Return an OnboardingChecklistItem only if actor can access its client_org."""
    return get_accessible_checklist_items(user=user).filter(id=item_id).first()
