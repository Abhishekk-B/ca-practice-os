"""Asynchronous notification dispatcher on the `notifications` queue."""
import logging

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from .models import Notification, NotificationChannel, NotificationStatus

logger = logging.getLogger(__name__)


@shared_task(queue="notifications", bind=True, max_retries=3)
def dispatch_notification(self, notification_id: str) -> str:
    """Deliver a queued notification via Email or In-App channel."""
    notification = (
        Notification.objects.select_related("recipient").filter(id=notification_id).first()
    )
    if notification is None:
        logger.warning("dispatch_notification skipped; missing notification_id=%s", notification_id)
        return "MISSING"

    try:
        if notification.channel == NotificationChannel.EMAIL:
            send_mail(
                subject=notification.title,
                message=notification.body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[notification.recipient.email],
                fail_silently=False,
            )

        notification.status = NotificationStatus.SENT
        notification.sent_at = timezone.now()
        notification.save(update_fields=["status", "sent_at", "updated_at"])
        return notification.status
    except Exception as exc:
        notification.status = NotificationStatus.FAILED
        notification.save(update_fields=["status", "updated_at"])
        logger.exception("Failed dispatching notification=%s", notification_id)
        raise self.retry(exc=exc, countdown=10)
