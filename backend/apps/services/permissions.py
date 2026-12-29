"""DRF permissions for service catalog and subscriptions."""
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.accounts.models import UserRole


class ServiceCatalogPermission(BasePermission):
    """All CA staff can read catalog; only Partners can modify catalog entries."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return user.is_ca_staff or user.is_client_user
        return user.role in {UserRole.MANAGING_PARTNER, UserRole.PARTNER}
