import os
import sys
from pathlib import Path

from celery import Celery
from celery.schedules import crontab
from kombu import Exchange, Queue

BASE_DIR = Path(__file__).resolve().parent.parent
APPS_DIR = BASE_DIR / "apps"
if str(APPS_DIR) not in sys.path:
    sys.path.insert(0, str(APPS_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("ca_practice_os")
app.config_from_object("django.conf:settings", namespace="CELERY")

app.conf.task_queues = (
    Queue("default", Exchange("default"), routing_key="default"),
    Queue("notifications", Exchange("notifications"), routing_key="notifications"),
    Queue("ai_heavy", Exchange("ai_heavy"), routing_key="ai_heavy"),
)
app.conf.task_default_queue = "default"
app.conf.task_default_exchange = "default"
app.conf.task_default_routing_key = "default"

app.conf.beat_schedule = {
    "generate-upcoming-compliance-events-daily": {
        "task": "apps.compliance.tasks.generate_upcoming_compliance_events_task",
        "schedule": crontab(hour=1, minute=0),
        "options": {"queue": "default"},
    },
}

app.autodiscover_tasks()
