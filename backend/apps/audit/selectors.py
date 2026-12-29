"""Read-only selectors for audit logs."""
from django.db.models import QuerySet

from apps.accounts.models import User, UserRole

from .models import AuditLog


def get_audit_logs_for_user(*, user: User) -> QuerySet[AuditLog]:
    """Return audit logs scoped strictly to Partners and Managing Partners."""
    if not user or not user.is_authenticated:
        return AuditLog.objects.none()
    if user.role in {UserRole.MANAGING_PARTNER, UserRole.PARTNER}:
        return AuditLog.objects.select_related("actor").all()
    return AuditLog.objects.none()
