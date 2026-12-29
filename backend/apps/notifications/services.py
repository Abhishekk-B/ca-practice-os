"""Service layer for queuing and reading user notifications."""
from typing import Any
from uuid import UUID

from django.db import transaction
from django.http import Http404
from django.utils import timezone

from apps.accounts.models import User

from .models import Notification, NotificationChannel, NotificationStatus
from .selectors import get_notifications_for_user
from .tasks import dispatch_notification


@transaction.atomic
def enqueue_notification(
    *,
    recipient: User,
    channel: str,
    template_key: str,
    title: str,
    body: str,
    payload_json: dict[str, Any] | None = None,
) -> Notification:
    """Persist a Notification and dispatch async delivery on `notifications` queue."""
    notification = Notification.objects.create(
        recipient=recipient,
        channel=channel,
        template_key=template_key,
        title=title,
        body=body,
        status=NotificationStatus.PENDING,
        payload_json=payload_json or {},
    )
    notif_id = str(notification.id)
    transaction.on_commit(lambda: dispatch_notification.delay(notif_id))
    return notification


@transaction.atomic
def notify_task_event(
    *,
    recipient: User,
    template_key: str,
    title: str,
    body: str,
    payload_json: dict[str, Any] | None = None,
) -> list[Notification]:
    """Queue both In-App and Email notifications for a task lifecycle event."""
    return [
        enqueue_notification(
            recipient=recipient,
            channel=NotificationChannel.IN_APP,
            template_key=template_key,
            title=title,
            body=body,
            payload_json=payload_json,
        ),
        enqueue_notification(
            recipient=recipient,
            channel=NotificationChannel.EMAIL,
            template_key=template_key,
            title=title,
            body=body,
            payload_json=payload_json,
        ),
    ]


@transaction.atomic
def mark_notification_read(*, actor: User, notification_id: str | UUID) -> Notification:
    """Mark a notification belonging to actor as read."""
    notification = get_notifications_for_user(user=actor).filter(id=notification_id).first()
    if notification is None:
        raise Http404("Notification not found.")

    if not notification.is_read:
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save(update_fields=["is_read", "read_at", "updated_at"])
    return notification
