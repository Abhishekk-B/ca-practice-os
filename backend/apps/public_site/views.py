"""Thin public endpoints for firm profile and rate-limited prospect inquiries."""
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import get_client_ip

from . import selectors, services
from .serializers import PublicInquirySerializer
from .throttles import PublicInquiryAnonThrottle


class FirmProfileView(APIView):
    """Return publicly published CA firm profile."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request: Request) -> Response:
        return Response(selectors.get_published_firm_profile(), status=status.HTTP_200_OK)


class PublicInquiryCreateView(APIView):
    """Rate-limited inquiry endpoint creating a PROSPECT record in clients."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [PublicInquiryAnonThrottle]

    def post(self, request: Request) -> Response:
        serializer = PublicInquirySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        prospect = services.submit_public_inquiry(
            data=serializer.validated_data,
            ip_address=get_client_ip(request),
        )
        return Response(
            {
                "id": str(prospect.id),
                "status": prospect.status,
                "message": "Inquiry received. Our team will review your request.",
            },
            status=status.HTTP_201_CREATED,
        )
