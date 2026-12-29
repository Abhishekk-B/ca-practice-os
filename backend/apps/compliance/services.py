"""Business logic for compliance templates, idempotent event generation, and Partner overrides."""
import calendar
from datetime import date, timedelta
from typing import Any
from uuid import UUID

from django.db import transaction
from django.http import Http404
from django.utils import timezone
from rest_framework import status

from apps.accounts.models import User, UserRole
from apps.audit.services import log_audit_event
from apps.core.exceptions import ApplicationError
from apps.services.models import ClientServiceSubscription

from .models import (
    ComplianceEvent,
    ComplianceEventStatus,
    ComplianceFrequency,
    ComplianceTemplate,
)
from .selectors import get_compliance_event_for_actor


def _indian_fy_label(target_date: date) -> str:
    """Compute FY string (e.g., 2025-26 for Apr 2025 - Mar 2026) from a calendar date."""
    start_year = target_date.year if target_date.month >= 4 else target_date.year - 1
    end_short = str((start_year + 1) % 100).zfill(2)
    return f"{start_year}-{end_short}"


def _clamped_date(year: int, month: int, day: int) -> date:
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(day, last_day))


def _compute_next_period(template: ComplianceTemplate, ref_date: date) -> tuple[str, date, str]:
    """
    Derive (period_key, due_date, fy) strictly from DB-configured ComplianceTemplate fields.
    # TODO(CA-VALIDATION): Confirm period-offset rules (e.g., filing in M+1 vs M) with CA.
    """
    if template.frequency == ComplianceFrequency.MONTHLY:
        due = _clamped_date(ref_date.year, ref_date.month, template.default_due_day)
        if due < ref_date:
            next_month = 1 if ref_date.month == 12 else ref_date.month + 1
            next_year = ref_date.year + 1 if ref_date.month == 12 else ref_date.year
            due = _clamped_date(next_year, next_month, template.default_due_day)
        period_key = f"{due.year:04d}-{due.month:02d}"
        return period_key, due, _indian_fy_label(due)

    if template.frequency == ComplianceFrequency.QUARTERLY:
        quarter_end_months = (3, 6, 9, 12)
        candidate_due: date | None = None
        for q_month in quarter_end_months:
            d = _clamped_date(ref_date.year, q_month, template.default_due_day)
            if d >= ref_date:
                candidate_due = d
                break
        if candidate_due is None:
            candidate_due = _clamped_date(ref_date.year + 1, 3, template.default_due_day)
        q_num = ((candidate_due.month - 1) // 3) + 1
        period_key = f"{candidate_due.year:04d}-Q{q_num}"
        return period_key, candidate_due, _indian_fy_label(candidate_due)

    # ANNUAL or ONE_TIME: schedule within the configured FY/year
    due = _clamped_date(ref_date.year, ref_date.month, template.default_due_day)
    if due < ref_date:
        due = _clamped_date(ref_date.year + 1, ref_date.month, template.default_due_day)
    fy = _indian_fy_label(due)
    return fy, due, fy


@transaction.atomic
def create_compliance_template(
    *,
    actor: User,
    data: dict[str, Any],
    ip_address: str | None = None,
) -> ComplianceTemplate:
    """Create a configurable ComplianceTemplate (Partners/Managing Partners only)."""
    if actor.role not in {UserRole.MANAGING_PARTNER, UserRole.PARTNER}:
        raise ApplicationError(
            message="Only Partners can create compliance templates.",
            code="PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    template = ComplianceTemplate.objects.create(
        name=data["name"].strip(),
        service=data["service"],
        applicable_entity_types=data.get("applicable_entity_types", []),
        frequency=data["frequency"],
        default_due_day=data["default_due_day"],
        lead_time_days=data.get("lead_time_days", 15),
        is_active=data.get("is_active", True),
    )
    log_audit_event(
        actor=actor,
        action="COMPLIANCE_TEMPLATE_CREATED",
        target_type="ComplianceTemplate",
        target_id=template.id,
        ip_address=ip_address,
        diff_json={
            "name": template.name,
            "frequency": template.frequency,
            "default_due_day": template.default_due_day,
        },
    )
    return template


@transaction.atomic
def generate_upcoming_compliance_events(*, reference_date: date | None = None) -> int:
    """
    Idempotently generate upcoming ComplianceEvents for active ClientServiceSubscriptions
    whose template due date falls within template.lead_time_days of reference_date.
    """
    ref_date = reference_date or timezone.localdate()
    created_count = 0

    subscriptions = (
        ClientServiceSubscription.objects.select_related("client_org", "service")
        .filter(is_active=True, client_org__is_deleted=False, service__is_active=True)
    )

    templates_by_service: dict[UUID, list[ComplianceTemplate]] = {}
    for tpl in ComplianceTemplate.objects.filter(is_active=True):
        templates_by_service.setdefault(tpl.service_id, []).append(tpl)

    for sub in subscriptions:
        templates = templates_by_service.get(sub.service_id, [])
        for tpl in templates:
            allowed_entities = tpl.applicable_entity_types or []
            if allowed_entities and sub.client_org.entity_type not in allowed_entities:
                continue

            period_key, due_date, fy = _compute_next_period(tpl, ref_date)
            horizon = ref_date + timedelta(days=tpl.lead_time_days)
            if due_date > horizon:
                continue

            _, created = ComplianceEvent.objects.get_or_create(
                client_org=sub.client_org,
                template=tpl,
                period_key=period_key,
                defaults={
                    "fy": fy,
                    "due_date": due_date,
                    "status": ComplianceEventStatus.UPCOMING,
                },
            )
            if created:
                created_count += 1

    return created_count


@transaction.atomic
def override_compliance_event_date(
    *,
    actor: User,
    event_id: str | UUID,
    override_date: date,
    override_reason: str = "",
    ip_address: str | None = None,
) -> ComplianceEvent:
    """Allow a Partner/Managing Partner to override a ComplianceEvent due date with audit logging."""
    if actor.role not in {UserRole.MANAGING_PARTNER, UserRole.PARTNER}:
        raise ApplicationError(
            message="Only Partners can override compliance event dates.",
            code="PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    event = get_compliance_event_for_actor(user=actor, event_id=event_id)
    if event is None:
        raise Http404("Compliance event not found.")

    previous_override = event.override_date
    event.override_date = override_date
    event.override_reason = override_reason.strip()
    event.save(update_fields=["override_date", "override_reason", "updated_at"])

    log_audit_event(
        actor=actor,
        action="COMPLIANCE_EVENT_DATE_OVERRIDDEN",
        target_type="ComplianceEvent",
        target_id=event.id,
        client_org_id=event.client_org_id,
        ip_address=ip_address,
        diff_json={
            "due_date": str(event.due_date),
            "previous_override_date": str(previous_override) if previous_override else None,
            "override_date": str(override_date),
            "reason": event.override_reason,
        },
    )
    return event
