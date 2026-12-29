"""Thin DRF ViewSets for compliance templates, events, and Partner overrides."""
from django.db.models import QuerySet
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.permissions import IsPartnerOrAbove
from apps.audit.services import get_client_ip

from . import selectors, services
from .models import ComplianceEvent, ComplianceTemplate
from .permissions import ComplianceTemplatePermission
from .serializers import (
    ComplianceDateOverrideSerializer,
    ComplianceEventSerializer,
    ComplianceTemplateSerializer,
)


class ComplianceTemplateViewSet(viewsets.ModelViewSet):
    """Rule-driven compliance templates."""

    serializer_class = ComplianceTemplateSerializer
    permission_classes = [ComplianceTemplatePermission]
    filterset_fields = ["service", "frequency", "is_active"]

    def get_queryset(self) -> QuerySet[ComplianceTemplate]:
        return selectors.get_compliance_templates(user=self.request.user)

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        template = services.create_compliance_template(
            actor=request.user,
            data=serializer.validated_data,
            ip_address=get_client_ip(request),
        )
        return Response(self.get_serializer(template).data, status=status.HTTP_201_CREATED)


class ComplianceEventViewSet(viewsets.ReadOnlyModelViewSet):
    """Role-scoped ComplianceEvents with explicit Partner date-override action."""

    serializer_class = ComplianceEventSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["client_org", "fy", "status", "template"]
    ordering_fields = ["due_date", "created_at"]

    def get_queryset(self) -> QuerySet[ComplianceEvent]:
        return selectors.get_accessible_compliance_events(user=self.request.user)

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[IsPartnerOrAbove],
        url_path="override-date",
    )
    def override_date(self, request: Request, pk=None) -> Response:
        serializer = ComplianceDateOverrideSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event = services.override_compliance_event_date(
            actor=request.user,
            event_id=pk,
            override_date=serializer.validated_data["override_date"],
            override_reason=serializer.validated_data["override_reason"],
            ip_address=get_client_ip(request),
        )
        return Response(self.get_serializer(event).data, status=status.HTTP_200_OK)
