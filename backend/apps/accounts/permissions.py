"""DRF RBAC permission classes for CA PracticeOS."""
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from .models import UserRole


class IsCAStaff(BasePermission):
    """Allow access only to authenticated CA firm staff roles."""

    message = "Access restricted to CA firm staff."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and user.is_ca_staff)


class IsClientUser(BasePermission):
    """Allow access only to authenticated client portal users."""

    message = "Access restricted to client portal users."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and user.is_client_user)


class IsManagingPartner(BasePermission):
    """Allow access only to Managing Partners."""

    message = "Access restricted to Managing Partners."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and user.role == UserRole.MANAGING_PARTNER)


class IsPartnerOrAbove(BasePermission):
    """Allow access to Partners and Managing Partners."""

    message = "Access restricted to Partners."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.role in {UserRole.MANAGING_PARTNER, UserRole.PARTNER}
        )


class IsManagerOrAbove(BasePermission):
    """Allow access to Managers, Partners, and Managing Partners."""

    message = "Access restricted to Managers and Partners."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.role in {UserRole.MANAGING_PARTNER, UserRole.PARTNER, UserRole.MANAGER}
        )
