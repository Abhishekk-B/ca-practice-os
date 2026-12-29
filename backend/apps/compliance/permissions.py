"""DRF permissions for compliance templates and events."""
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.accounts.models import UserRole


class ComplianceTemplatePermission(BasePermission):
    """CA staff can view templates; Partners can create/update templates."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        if not user or not user.is_authenticated or not user.is_ca_staff:
            return False
        if request.method in SAFE_METHODS:
            return True
        return user.role in {UserRole.MANAGING_PARTNER, UserRole.PARTNER}
