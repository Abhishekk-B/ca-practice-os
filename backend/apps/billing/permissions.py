"""DRF permission classes for billing endpoints."""
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.accounts.models import UserRole

BILLING_WRITE_ROLES = frozenset(
    {UserRole.MANAGING_PARTNER, UserRole.PARTNER, UserRole.BILLING_ADMIN}
)


class BillingInvoicePermission(BasePermission):
    """
    - CLIENT_ACCOUNTANT and ARTICLE_ASSISTANT are strictly blocked from viewing/paying invoices.
    - CLIENT_ADMIN & MANAGER have read-only access to scoped invoices.
    - MANAGING_PARTNER, PARTNER, BILLING_ADMIN may create/update/send/record payments.
    """

    message = "You do not have permission to access billing records."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.role in {UserRole.CLIENT_ACCOUNTANT, UserRole.ARTICLE_ASSISTANT}:
            return False
        if request.method in SAFE_METHODS:
            return user.is_ca_staff or user.role == UserRole.CLIENT_ADMIN
        return user.role in BILLING_WRITE_ROLES


class BillingWritePermission(BasePermission):
    """Restrict write/action endpoints (send, record-payment) to billing admins and partners."""

    message = "Only Partners and Billing Admins can perform this billing action."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and user.role in BILLING_WRITE_ROLES)
