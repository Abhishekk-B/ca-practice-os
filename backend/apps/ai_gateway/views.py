from django.db.models import QuerySet
from rest_framework import viewsets

from apps.accounts.permissions import IsCAStaff

from .models import AIUsageLog
from .selectors import get_accessible_ai_usage_logs
from .serializers import AIUsageLogSerializer


class AIUsageLogViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only telemetry endpoint for CA firm staff."""

    serializer_class = AIUsageLogSerializer
    permission_classes = [IsCAStaff]
    filterset_fields = ["client_org", "feature", "provider"]

    def get_queryset(self) -> QuerySet[AIUsageLog]:
        return get_accessible_ai_usage_logs(user=self.request.user)
