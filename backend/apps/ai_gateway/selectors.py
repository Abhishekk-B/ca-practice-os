"""Role-scoped selectors for AI usage telemetry."""
from django.db.models import QuerySet

from apps.accounts.models import User
from apps.clients.selectors import get_accessible_client_orgs

from .models import AIUsageLog


def get_accessible_ai_usage_logs(*, user: User) -> QuerySet[AIUsageLog]:
    """Return AIUsageLogs strictly scoped to CA staff's accessible client_orgs."""
    if not user or not user.is_authenticated or not user.is_ca_staff:
        return AIUsageLog.objects.none()
    accessible_orgs = get_accessible_client_orgs(user=user)
    return AIUsageLog.objects.select_related("client_org").filter(client_org__in=accessible_orgs)
