"""Thin DRF view for the Client Portal dashboard."""
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsClientUser

from . import selectors


class PortalDashboardView(APIView):
    """GET /api/v1/portal/dashboard/ — strictly scoped to client's linked orgs."""

    permission_classes = [IsClientUser]

    def get(self, request: Request) -> Response:
        summary = selectors.get_portal_dashboard_summary(user=request.user)
        return Response(summary, status=status.HTTP_200_OK)
