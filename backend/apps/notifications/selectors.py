"""Role-scoped read selectors for user notifications."""
from django.db.models import QuerySet

from apps.accounts.models import User

from .models import Notification


def get_notifications_for_user(*, user: User) -> QuerySet[Notification]:
    """Return notifications belonging strictly to the authenticated recipient."""
    if not user or not user.is_authenticated:
        return Notification.objects.none()
    return Notification.objects.filter(recipient=user)
