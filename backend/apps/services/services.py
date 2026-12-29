"""Business logic for service catalog, client subscriptions, and onboarding checklists."""
from datetime import date
from typing import Any
from uuid import UUID

from django.db import transaction
from django.http import Http404
from django.utils import timezone
from rest_framework import status

from apps.accounts.models import User, UserRole
from apps.audit.services import log_audit_event
from apps.clients.selectors import get_client_org_for_actor
from apps.core.exceptions import ApplicationError

from .models import ClientServiceSubscription, OnboardingChecklistItem, ServiceCatalog
from .selectors import get_checklist_item_for_actor

DEFAULT_FALLBACK_CHECKLIST = [
    "Collect KYC & statutory registration certificates",
    "Verify portal authorizations and credentials",
    "Assign engagement preparer and reviewer",
]


@transaction.atomic
def create_service_catalog_item(
    *,
    actor: User,
    data: dict[str, Any],
    ip_address: str | None = None,
) -> ServiceCatalog:
    """Create a ServiceCatalog entry (Partner/Managing Partner only)."""
    if actor.role not in {UserRole.MANAGING_PARTNER, UserRole.PARTNER}:
        raise ApplicationError(
            message="Only Partners can configure the firm service catalog.",
            code="PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    service = ServiceCatalog.objects.create(
        name=data["name"].strip(),
        category=data["category"],
        frequency=data["frequency"],
        default_fee_type=data["default_fee_type"],
        default_checklist_json=data.get("default_checklist_json", []),
        description=data.get("description", "").strip(),
        is_active=data.get("is_active", True),
    )
    log_audit_event(
        actor=actor,
        action="SERVICE_CATALOG_CREATED",
        target_type="ServiceCatalog",
        target_id=service.id,
        ip_address=ip_address,
        diff_json={"name": service.name, "category": service.category},
    )
    return service


@transaction.atomic
def subscribe_client_to_service(
    *,
    actor: User,
    client_org_id: str | UUID,
    service_id: UUID,
    start_date: date | None = None,
    ip_address: str | None = None,
) -> ClientServiceSubscription:
    """Subscribe an authorized ClientOrganization to a service and seed onboarding checklist."""
    if not actor.is_ca_staff:
        raise ApplicationError(
            message="Only CA firm staff can subscribe clients to services.",
            code="PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    client_org = get_client_org_for_actor(user=actor, client_org_id=client_org_id)
    if client_org is None:
        raise Http404("Client organization not found.")

    service = ServiceCatalog.objects.filter(id=service_id, is_active=True).first()
    if service is None:
        raise ApplicationError(
            message="Selected service was not found or is inactive.",
            code="INVALID_SERVICE",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    existing = ClientServiceSubscription.objects.filter(
        client_org=client_org, service=service, is_active=True
    ).first()
    if existing is not None:
        raise ApplicationError(
            message="Client is already actively subscribed to this service.",
            code="DUPLICATE_SUBSCRIPTION",
            status_code=status.HTTP_409_CONFLICT,
        )

    subscription = ClientServiceSubscription.objects.create(
        client_org=client_org,
        service=service,
        start_date=start_date or timezone.localdate(),
        is_active=True,
    )

    checklist_titles = service.default_checklist_json or DEFAULT_FALLBACK_CHECKLIST
    checklist_items = [
        OnboardingChecklistItem(
            client_org=client_org,
            subscription=subscription,
            title=str(title).strip(),
        )
        for title in checklist_titles
        if str(title).strip()
    ]
    if checklist_items:
        OnboardingChecklistItem.objects.bulk_create(checklist_items)

    log_audit_event(
        actor=actor,
        action="CLIENT_SERVICE_SUBSCRIBED",
        target_type="ClientServiceSubscription",
        target_id=subscription.id,
        client_org_id=client_org.id,
        ip_address=ip_address,
        diff_json={
            "service_id": str(service.id),
            "service_name": service.name,
            "checklist_items_created": len(checklist_items),
        },
    )
    return subscription


@transaction.atomic
def toggle_onboarding_checklist_item(
    *,
    actor: User,
    item_id: str | UUID,
    is_completed: bool,
    ip_address: str | None = None,
) -> OnboardingChecklistItem:
    """Mark an onboarding checklist item complete/incomplete."""
    if not actor.is_ca_staff:
        raise ApplicationError(
            message="Only CA firm staff can update onboarding checklists.",
            code="PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    item = get_checklist_item_for_actor(user=actor, item_id=item_id)
    if item is None:
        raise Http404("Checklist item not found.")

    item.is_completed = is_completed
    item.completed_by = actor if is_completed else None
    item.completed_at = timezone.now() if is_completed else None
    item.save(update_fields=["is_completed", "completed_by", "completed_at", "updated_at"])

    log_audit_event(
        actor=actor,
        action="ONBOARDING_CHECKLIST_UPDATED",
        target_type="OnboardingChecklistItem",
        target_id=item.id,
        client_org_id=item.client_org_id,
        ip_address=ip_address,
        diff_json={"title": item.title, "is_completed": is_completed},
    )
    return item
