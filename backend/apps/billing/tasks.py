"""Idempotent Celery tasks for payment webhook processing on the `default` queue."""
import logging

from celery import shared_task

from .models import PaymentWebhookEvent

logger = logging.getLogger(__name__)


@shared_task(queue="default", bind=True, max_retries=3)
def process_payment_webhook(self, webhook_event_id: str) -> str:
    """Process a persisted PaymentWebhookEvent asynchronously using UUID string only."""
    from .services import apply_gateway_payment_from_webhook

    webhook_event = PaymentWebhookEvent.objects.filter(id=webhook_event_id).first()
    if webhook_event is None:
        logger.warning("process_payment_webhook skipped; missing id=%s", webhook_event_id)
        return "MISSING"

    return apply_gateway_payment_from_webhook(webhook_event=webhook_event)
