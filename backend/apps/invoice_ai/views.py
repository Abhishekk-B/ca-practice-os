"""Thin DRF views for invoice OCR extraction and HITL verification."""
from uuid import UUID

from django.db.models import QuerySet
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsCAStaff
from apps.audit.services import get_client_ip

from . import selectors, services
from .models import ExtractedInvoice
from .serializers import (
    ExtractedInvoiceSerializer,
    ExtractInvoiceRequestSerializer,
    VerifyExtractedInvoiceSerializer,
)


class ExtractInvoiceStartView(APIView):
    """POST /api/v1/clients/{uuid}/invoices/extract/ (202 Accepted)."""

    permission_classes = [IsCAStaff]

    def post(self, request: Request, client_id: UUID) -> Response:
        serializer = ExtractInvoiceRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        extracted = services.initiate_invoice_extraction(
            actor=request.user,
            client_org_id=client_id,
            document_version_id=serializer.validated_data["document_version_id"],
            ip_address=get_client_ip(request),
        )
        return Response(ExtractedInvoiceSerializer(extracted).data, status=status.HTTP_202_ACCEPTED)


class ExtractedInvoiceViewSet(viewsets.ReadOnlyModelViewSet):
    """Role-scoped ExtractedInvoice retrieval and HITL PATCH verify endpoint."""

    serializer_class = ExtractedInvoiceSerializer
    permission_classes = [IsCAStaff]
    filterset_fields = ["client_org", "status", "is_verified"]

    def get_queryset(self) -> QuerySet[ExtractedInvoice]:
        return selectors.get_accessible_extracted_invoices(user=self.request.user)

    @action(detail=True, methods=["patch"], url_path="verify")
    def verify(self, request: Request, pk: UUID | None = None) -> Response:
        serializer = VerifyExtractedInvoiceSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        verified = services.verify_extracted_invoice(
            actor=request.user,
            extracted_id=pk,
            data=serializer.validated_data,
            ip_address=get_client_ip(request),
        )
        return Response(ExtractedInvoiceSerializer(verified).data, status=status.HTTP_200_OK)
