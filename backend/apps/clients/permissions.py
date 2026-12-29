"""DRF permission classes for client CRM resources."""
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.accounts.models import UserRole


class ClientOrganizationPermission(BasePermission):
    """Allow Partners to create/delete; assigned CA staff to read/update; clients read-only."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return user.is_ca_staff or user.is_client_user
        if request.method == "POST":
            return user.role in {UserRole.MANAGING_PARTNER, UserRole.PARTNER}
        if request.method == "DELETE":
            return user.role in {UserRole.MANAGING_PARTNER, UserRole.PARTNER}
        return user.is_ca_staff
