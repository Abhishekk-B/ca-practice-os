"""Read-only AuditLog ViewSet restricted to Partners."""
from django.db.models import QuerySet
from rest_framework import viewsets

from apps.accounts.permissions import IsPartnerOrAbove

from .models import AuditLog
from .selectors import get_audit_logs_for_user
from .serializers import AuditLogSerializer


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only endpoint for inspecting append-only audit logs."""

    serializer_class = AuditLogSerializer
    permission_classes = [IsPartnerOrAbove]
    filterset_fields = ["action", "target_type", "client_org_id"]
    ordering_fields = ["created_at"]

    def get_queryset(self) -> QuerySet[AuditLog]:
        return get_audit_logs_for_user(user=self.request.user)
