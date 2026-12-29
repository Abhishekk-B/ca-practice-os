"""Service helpers for emitting append-only audit events."""
from typing import Any
from uuid import UUID

from django.db import transaction
from rest_framework.request import Request

from .models import AuditLog


def get_client_ip(request: Request | None) -> str | None:
    """Extract client IP address from DRF/Django request headers."""
    if request is None:
        return None
    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip() or None
    return request.META.get("REMOTE_ADDR") or None


@transaction.atomic
def log_audit_event(
    *,
    action: str,
    target_type: str,
    target_id: str | UUID,
    actor: Any = None,
    client_org_id: str | UUID | None = None,
    ip_address: str | None = None,
    diff_json: dict[str, Any] | None = None,
) -> AuditLog:
    """Persist an immutable AuditLog entry."""
    resolved_actor = actor if getattr(actor, "is_authenticated", False) else None
    actor_email = getattr(resolved_actor, "email", "") if resolved_actor else ""
    parsed_client_org_id = UUID(str(client_org_id)) if client_org_id else None

    return AuditLog.objects.create(
        actor=resolved_actor,
        actor_email=actor_email,
        client_org_id=parsed_client_org_id,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        ip_address=ip_address,
        diff_json=diff_json or {},
    )
