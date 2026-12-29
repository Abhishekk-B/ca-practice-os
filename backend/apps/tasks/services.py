"""Business logic for maker-checker tasks, comments, and time logs."""
from datetime import date
from typing import Any
from uuid import UUID

from django.db import transaction
from django.http import Http404
from rest_framework import status

from apps.accounts.models import User, UserRole
from apps.audit.services import log_audit_event
from apps.clients.selectors import get_client_org_for_actor
from apps.compliance.models import ComplianceEvent, ComplianceEventStatus
from apps.core.exceptions import ApplicationError
from apps.notifications.services import notify_task_event

from .models import EXTERNAL_STATUS_MAP, Task, TaskComment, TaskPriority, TaskStatus, TimeLog
from .selectors import get_task_for_actor

ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    TaskStatus.NOT_STARTED: frozenset({TaskStatus.IN_PROGRESS}),
    TaskStatus.IN_PROGRESS: frozenset({TaskStatus.UNDER_REVIEW}),
    TaskStatus.UNDER_REVIEW: frozenset({TaskStatus.APPROVED, TaskStatus.CHANGES_REQUESTED}),
    TaskStatus.CHANGES_REQUESTED: frozenset({TaskStatus.IN_PROGRESS, TaskStatus.UNDER_REVIEW}),
    TaskStatus.APPROVED: frozenset({TaskStatus.COMPLETED}),
    TaskStatus.COMPLETED: frozenset(),
}

REVIEW_APPROVAL_ROLES = frozenset(
    {UserRole.MANAGING_PARTNER, UserRole.PARTNER, UserRole.MANAGER}
)
REVIEW_APPROVAL_STATES = frozenset(
    {TaskStatus.APPROVED, TaskStatus.CHANGES_REQUESTED, TaskStatus.COMPLETED}
)


def _resolve_staff_member(user_id: UUID | None, label: str) -> User | None:
    if user_id is None:
        return None
    user = User.objects.filter(id=user_id, is_active=True).first()
    if user is None or not user.is_ca_staff:
        raise ApplicationError(
            message=f"{label} must be an active CA firm staff member.",
            code="INVALID_STAFF_USER",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return user


@transaction.atomic
def create_task(
    *,
    actor: User,
    data: dict[str, Any],
    ip_address: str | None = None,
) -> Task:
    """Create a task on an authorized client_org and notify assignee if present."""
    if not actor.is_ca_staff:
        raise ApplicationError(
            message="Only CA firm staff can create engagement tasks.",
            code="PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    client_org = get_client_org_for_actor(user=actor, client_org_id=data["client_org_id"])
    if client_org is None:
        raise Http404("Client organization not found.")

    compliance_event = None
    if data.get("compliance_event_id"):
        compliance_event = ComplianceEvent.objects.filter(
            id=data["compliance_event_id"], client_org=client_org
        ).first()
        if compliance_event is None:
            raise ApplicationError(
                message="Compliance event does not belong to the target client organization.",
                code="INVALID_COMPLIANCE_EVENT",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

    assignee = _resolve_staff_member(data.get("assignee_id"), "Assignee")
    reviewer = _resolve_staff_member(data.get("reviewer_id"), "Reviewer")

    task = Task.objects.create(
        client_org=client_org,
        compliance_event=compliance_event,
        title=data["title"].strip(),
        description=data.get("description", "").strip(),
        assignee=assignee,
        reviewer=reviewer,
        priority=data.get("priority", TaskPriority.MEDIUM),
        due_date=data.get("due_date"),
        status=TaskStatus.NOT_STARTED,
        external_status=EXTERNAL_STATUS_MAP[TaskStatus.NOT_STARTED],
    )

    log_audit_event(
        actor=actor,
        action="TASK_CREATED",
        target_type="Task",
        target_id=task.id,
        client_org_id=client_org.id,
        ip_address=ip_address,
        diff_json={
            "title": task.title,
            "assignee_id": str(assignee.id) if assignee else None,
            "reviewer_id": str(reviewer.id) if reviewer else None,
        },
    )

    if assignee is not None:
        notify_task_event(
            recipient=assignee,
            template_key="TASK_ASSIGNED",
            title=f"New Task Assigned: {task.title}",
            body=f"You have been assigned '{task.title}' for {client_org.name}.",
            payload_json={"task_id": str(task.id), "client_org_id": str(client_org.id)},
        )

    return task


@transaction.atomic
def transition_task(
    *,
    actor: User,
    task_id: str | UUID,
    target_status: str,
    comment_note: str = "",
    ip_address: str | None = None,
) -> Task:
    """Enforce maker-checker state transitions, role checks, audit logs, and notifications."""
    if not actor.is_ca_staff:
        raise ApplicationError(
            message="Only CA firm staff can transition task states.",
            code="PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    task = get_task_for_actor(user=actor, task_id=task_id)
    if task is None:
        raise Http404("Task not found.")

    allowed_targets = ALLOWED_TRANSITIONS.get(task.status, frozenset())
    if target_status not in allowed_targets:
        raise ApplicationError(
            message=f"Invalid transition from '{task.status}' to '{target_status}'.",
            code="INVALID_STATE_TRANSITION",
            status_code=status.HTTP_409_CONFLICT,
        )

    if target_status in REVIEW_APPROVAL_STATES:
        if actor.role not in REVIEW_APPROVAL_ROLES:
            raise ApplicationError(
                message="Only Managers or Partners can review, approve, or complete tasks.",
                code="MAKER_CHECKER_FORBIDDEN",
                status_code=status.HTTP_403_FORBIDDEN,
            )

    previous_status = task.status
    task.status = target_status
    task.external_status = EXTERNAL_STATUS_MAP[target_status]
    if target_status == TaskStatus.APPROVED:
        task.approver = actor

    task.save(update_fields=["status", "external_status", "approver", "updated_at"])

    if comment_note.strip():
        TaskComment.objects.create(
            task=task,
            author=actor,
            body=comment_note.strip(),
            is_internal=True,
        )

    if target_status == TaskStatus.COMPLETED and task.compliance_event_id is not None:
        ComplianceEvent.objects.filter(id=task.compliance_event_id).update(
            status=ComplianceEventStatus.COMPLETED
        )

    audit_action = "TASK_APPROVED" if target_status == TaskStatus.APPROVED else "TASK_TRANSITIONED"
    log_audit_event(
        actor=actor,
        action=audit_action,
        target_type="Task",
        target_id=task.id,
        client_org_id=task.client_org_id,
        ip_address=ip_address,
        diff_json={
            "from_status": previous_status,
            "to_status": target_status,
            "external_status": task.external_status,
        },
    )

    if target_status == TaskStatus.UNDER_REVIEW:
        recipient = task.reviewer or task.approver
        if recipient is not None:
            notify_task_event(
                recipient=recipient,
                template_key="TASK_SUBMITTED_FOR_REVIEW",
                title=f"Review Requested: {task.title}",
                body=f"{actor.full_name} submitted '{task.title}' for review.",
                payload_json={"task_id": str(task.id), "client_org_id": str(task.client_org_id)},
            )
    elif target_status == TaskStatus.APPROVED and task.assignee is not None:
        notify_task_event(
            recipient=task.assignee,
            template_key="TASK_APPROVED",
            title=f"Task Approved: {task.title}",
            body=f"{actor.full_name} approved '{task.title}'.",
            payload_json={"task_id": str(task.id), "client_org_id": str(task.client_org_id)},
        )

    return task


@transaction.atomic
def add_task_comment(
    *,
    actor: User,
    task_id: str | UUID,
    body: str,
    is_internal: bool = True,
) -> TaskComment:
    """Add an internal or external comment on an accessible task."""
    task = get_task_for_actor(user=actor, task_id=task_id)
    if task is None:
        raise Http404("Task not found.")

    if actor.is_client_user and is_internal:
        raise ApplicationError(
            message="Client users cannot post internal staff comments.",
            code="PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    return TaskComment.objects.create(
        task=task,
        author=actor,
        body=body.strip(),
        is_internal=is_internal,
    )


@transaction.atomic
def log_task_time(
    *,
    actor: User,
    task_id: str | UUID,
    logged_date: date,
    minutes: int,
    notes: str = "",
) -> TimeLog:
    """Log staff time on an accessible task."""
    if not actor.is_ca_staff:
        raise ApplicationError(
            message="Only CA firm staff can log task time.",
            code="PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    task = get_task_for_actor(user=actor, task_id=task_id)
    if task is None:
        raise Http404("Task not found.")

    return TimeLog.objects.create(
        task=task,
        user=actor,
        logged_date=logged_date,
        minutes=minutes,
        notes=notes.strip(),
    )
