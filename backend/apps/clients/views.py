"""Thin DRF ViewSets for client CRM resources."""
from django.db.models import QuerySet
from django.http import Http404
from rest_framework import status, viewsets
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.permissions import IsCAStaff, IsManagerOrAbove, IsPartnerOrAbove
from apps.audit.services import get_client_ip

from . import selectors, services
from .models import ClientContact, ClientGroup, ClientOrganization, StaffClientAssignment
from .permissions import ClientOrganizationPermission
from .serializers import (
    ClientContactSerializer,
    ClientGroupSerializer,
    ClientOrganizationSerializer,
    StaffClientAssignmentSerializer,
)


class ClientGroupViewSet(viewsets.ModelViewSet):
    """Manage client groups (Partner+ for creation, role-scoped reads)."""

    serializer_class = ClientGroupSerializer
    permission_classes = [IsCAStaff]
    http_method_names = ["get", "post", "head", "options"]

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsPartnerOrAbove()]
        return super().get_permissions()

    def get_queryset(self) -> QuerySet[ClientGroup]:
        return selectors.get_accessible_client_groups(user=self.request.user)

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        partner = serializer.validated_data.get("primary_partner")
        group = services.create_client_group(
            actor=request.user,
            name=serializer.validated_data["name"],
            primary_partner_id=partner.id if partner else None,
            notes=serializer.validated_data.get("notes", ""),
            ip_address=get_client_ip(request),
        )
        return Response(self.get_serializer(group).data, status=status.HTTP_201_CREATED)


class ClientOrganizationViewSet(viewsets.ModelViewSet):
    """Role-scoped ClientOrganization endpoints."""

    serializer_class = ClientOrganizationSerializer
    permission_classes = [ClientOrganizationPermission]
    filterset_fields = ["status", "entity_type", "group"]
    ordering_fields = ["name", "created_at"]

    def get_queryset(self) -> QuerySet[ClientOrganization]:
        return selectors.get_accessible_client_orgs(user=self.request.user)

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        client_org = services.create_client_organization(
            actor=request.user,
            data=serializer.validated_data,
            ip_address=get_client_ip(request),
        )
        return Response(self.get_serializer(client_org).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request: Request, *args, **kwargs) -> Response:
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = services.update_client_organization(
            actor=request.user,
            client_org_id=instance.id,
            data=serializer.validated_data,
            ip_address=get_client_ip(request),
        )
        return Response(self.get_serializer(updated).data, status=status.HTTP_200_OK)

    def update(self, request: Request, *args, **kwargs) -> Response:
        return self.partial_update(request, *args, **kwargs)

    def destroy(self, request: Request, *args, **kwargs) -> Response:
        instance = self.get_object()
        services.soft_delete_client_organization(
            actor=request.user,
            client_org_id=instance.id,
            ip_address=get_client_ip(request),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class ClientContactViewSet(viewsets.ModelViewSet):
    """Manage contacts scoped strictly to an accessible ClientOrganization."""

    serializer_class = ClientContactSerializer
    permission_classes = [IsCAStaff]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self) -> QuerySet[ClientContact]:
        client_id = self.kwargs["client_id"]
        if selectors.get_client_org_for_actor(user=self.request.user, client_org_id=client_id) is None:
            raise Http404("Client organization not found.")
        return selectors.get_client_contacts_for_actor(
            user=self.request.user,
            client_org_id=client_id,
        )

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        contact = services.add_client_contact(
            actor=request.user,
            client_org_id=self.kwargs["client_id"],
            full_name=serializer.validated_data["full_name"],
            email=serializer.validated_data["email"],
            phone=serializer.validated_data.get("phone", ""),
            designation=serializer.validated_data.get("designation", ""),
            is_primary=serializer.validated_data.get("is_primary", False),
            user_id=serializer.validated_data.get("user_id"),
            ip_address=get_client_ip(request),
        )
        return Response(self.get_serializer(contact).data, status=status.HTTP_201_CREATED)


class StaffClientAssignmentViewSet(viewsets.ModelViewSet):
    """Assign CA staff to a ClientOrganization."""

    serializer_class = StaffClientAssignmentSerializer
    permission_classes = [IsCAStaff]
    http_method_names = ["get", "post", "head", "options"]

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsManagerOrAbove()]
        return super().get_permissions()

    def get_queryset(self) -> QuerySet[StaffClientAssignment]:
        client_id = self.kwargs["client_id"]
        if selectors.get_client_org_for_actor(user=self.request.user, client_org_id=client_id) is None:
            raise Http404("Client organization not found.")
        return selectors.get_staff_assignments_for_actor(
            user=self.request.user,
            client_org_id=client_id,
        )

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assignment = services.assign_staff_to_client(
            actor=request.user,
            client_org_id=self.kwargs["client_id"],
            staff_user_id=serializer.validated_data["staff_user_id"],
            assignment_role=serializer.validated_data.get("assignment_role", "ENGAGEMENT_STAFF"),
            ip_address=get_client_ip(request),
        )
        return Response(self.get_serializer(assignment).data, status=status.HTTP_201_CREATED)
