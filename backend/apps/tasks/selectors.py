"""Role-scoped read selectors for tasks, comments, and time logs."""
from uuid import UUID

from django.db.models import QuerySet

from apps.accounts.models import User
from apps.clients.selectors import get_accessible_client_orgs

from .models import Task, TaskComment, TimeLog


def get_accessible_tasks(*, user: User) -> QuerySet[Task]:
    """Return Tasks strictly scoped to ClientOrganizations accessible by user."""
    accessible_orgs = get_accessible_client_orgs(user=user)
    return Task.objects.select_related(
        "client_org",
        "compliance_event",
        "assignee",
        "reviewer",
        "approver",
    ).filter(client_org__in=accessible_orgs)


def get_task_for_actor(*, user: User, task_id: str | UUID) -> Task | None:
    """Return a Task only if actor can access its client_org."""
    return get_accessible_tasks(user=user).filter(id=task_id).first()


def get_comments_for_task(*, user: User, task_id: str | UUID) -> QuerySet[TaskComment]:
    """Return task comments; hide internal comments from client users."""
    task = get_task_for_actor(user=user, task_id=task_id)
    if task is None:
        return TaskComment.objects.none()
    qs = TaskComment.objects.select_related("author").filter(task=task)
    if user.is_client_user:
        qs = qs.filter(is_internal=False)
    return qs


def get_time_logs_for_task(*, user: User, task_id: str | UUID) -> QuerySet[TimeLog]:
    """Return time logs for a task (CA staff with client access only)."""
    if not user or not user.is_authenticated or not user.is_ca_staff:
        return TimeLog.objects.none()
    task = get_task_for_actor(user=user, task_id=task_id)
    if task is None:
        return TimeLog.objects.none()
    return TimeLog.objects.select_related("user").filter(task=task)
