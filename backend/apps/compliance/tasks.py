"""Idempotent Celery periodic task for generating upcoming compliance events."""
from datetime import date

from celery import shared_task

from . import services


@shared_task(queue="default")
def generate_upcoming_compliance_events_task(reference_date_iso: str | None = None) -> int:
    """Periodic task executed on `default` queue via django_celery_beat DatabaseScheduler."""
    ref_date = date.fromisoformat(reference_date_iso) if reference_date_iso else None
    return services.generate_upcoming_compliance_events(reference_date=ref_date)
