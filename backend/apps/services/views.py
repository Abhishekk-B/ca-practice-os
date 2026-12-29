"""Thin DRF ViewSets for service catalog, subscriptions, and checklists."""
from django.db.models import QuerySet
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.permissions import IsCAStaff
from apps.audit.services import get_client_ip
from apps.core.exceptions import ApplicationError

from . import selectors, services
from .models import ClientServiceSubscription, OnboardingChecklistItem, ServiceCatalog
from .permissions import ServiceCatalogPermission
from .serializers import (
    ClientServiceSubscriptionSerializer,
    OnboardingChecklistItemSerializer,
    ServiceCatalogSerializer,
    SubscribeClientServiceSerializer,
    ToggleChecklistSerializer,
)


class ServiceCatalogViewSet(viewsets.ModelViewSet):
    """Master catalog of CA firm services."""

    serializer_class = ServiceCatalogSerializer
    permission_classes = [ServiceCatalogPermission]
    filterset_fields = ["category", "frequency", "is_active"]

    def get_queryset(self) -> QuerySet[ServiceCatalog]:
        return selectors.get_service_catalog(user=self.request.user)

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = services.create_service_catalog_item(
            actor=request.user,
            data=serializer.validated_data,
            ip_address=get_client_ip(request),
        )
        return Response(self.get_serializer(item).data, status=status.HTTP_201_CREATED)


class ClientServiceSubscriptionViewSet(viewsets.ModelViewSet):
    """Role-scoped client service subscriptions."""

    serializer_class = ClientServiceSubscriptionSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["client_org", "service", "is_active"]
    http_method_names = ["get", "post", "head", "options"]

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsCAStaff()]
        return super().get_permissions()

    def get_queryset(self) -> QuerySet[ClientServiceSubscription]:
        qs = selectors.get_accessible_subscriptions(user=self.request.user)
        client_id = self.kwargs.get("client_id")
        if client_id:
            qs = qs.filter(client_org_id=client_id)
        return qs

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = SubscribeClientServiceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target_client_id = self.kwargs.get("client_id") or serializer.validated_data.get(
            "client_org_id"
        )
        if not target_client_id:
            raise ApplicationError(
                message="client_org_id is required.",
                code="VALIDATION_ERROR",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        subscription = services.subscribe_client_to_service(
            actor=request.user,
            client_org_id=target_client_id,
            service_id=serializer.validated_data["service_id"],
            start_date=serializer.validated_data.get("start_date"),
            ip_address=get_client_ip(request),
        )
        return Response(
            ClientServiceSubscriptionSerializer(subscription).data,
            status=status.HTTP_201_CREATED,
        )


class OnboardingChecklistItemViewSet(viewsets.ReadOnlyModelViewSet):
    """Role-scoped onboarding checklist items with explicit toggle action."""

    serializer_class = OnboardingChecklistItemSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["client_org", "subscription", "is_completed"]

    def get_queryset(self) -> QuerySet[OnboardingChecklistItem]:
        return selectors.get_accessible_checklist_items(user=self.request.user)

    @action(detail=True, methods=["post"], permission_classes=[IsCAStaff], url_path="toggle")
    def toggle(self, request: Request, pk=None) -> Response:
        serializer = ToggleChecklistSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = services.toggle_onboarding_checklist_item(
            actor=request.user,
            item_id=pk,
            is_completed=serializer.validated_data["is_completed"],
            ip_address=get_client_ip(request),
        )
        return Response(self.get_serializer(item).data, status=status.HTTP_200_OK)
