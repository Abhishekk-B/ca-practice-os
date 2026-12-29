"""Thin DRF views for Document Vault and 2-step S3 upload/download."""
from uuid import UUID

from django.db.models import QuerySet
from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import get_client_ip
from apps.core.exceptions import ApplicationError

from . import selectors, services
from .models import Document
from .serializers import (
    ConfirmUploadSerializer,
    DocumentSerializer,
    DocumentVersionSerializer,
    UploadUrlRequestSerializer,
)


class DocumentViewSet(viewsets.ReadOnlyModelViewSet):
    """Role-scoped Document listing, detail, and CA-staff soft delete."""

    serializer_class = DocumentSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["client_org", "fy", "category", "status"]
    ordering_fields = ["created_at", "title"]

    def get_queryset(self) -> QuerySet[Document]:
        return selectors.get_accessible_documents(user=self.request.user)

    def destroy(self, request: Request, *args, **kwargs) -> Response:
        instance = self.get_object()
        services.soft_delete_document(
            actor=request.user,
            document_id=instance.id,
            ip_address=get_client_ip(request),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class ClientDocumentUploadUrlView(APIView):
    """Step 1: POST /api/v1/clients/{uuid}/documents/upload-url/"""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request, client_id: UUID) -> Response:
        serializer = UploadUrlRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = services.request_upload_url(
            actor=request.user,
            client_org_id=client_id,
            fy=serializer.validated_data["fy"],
            category=serializer.validated_data["category"],
            title=serializer.validated_data["title"],
            filename=serializer.validated_data["filename"],
            content_type=serializer.validated_data["content_type"],
            file_size_bytes=serializer.validated_data["file_size_bytes"],
            sha256_hash=serializer.validated_data["sha256_hash"],
            document_id=serializer.validated_data["document_id"],
            file_header_b64=serializer.validated_data["file_header_b64"],
            ip_address=get_client_ip(request),
        )
        return Response(
            {
                "document_id": str(result["document"].id),
                "version": DocumentVersionSerializer(result["version"]).data,
                "upload_url": result["upload_url"],
                "expires_in": result["expires_in"],
            },
            status=status.HTTP_201_CREATED,
        )


class DocumentConfirmUploadView(APIView):
    """Step 2: POST /api/v1/documents/{uuid}/confirm-upload/"""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request, document_id: UUID) -> Response:
        serializer = ConfirmUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        version = services.confirm_document_upload(
            actor=request.user,
            document_id=document_id,
            version_id=serializer.validated_data["version_id"],
            sha256_hash=serializer.validated_data["sha256_hash"],
            file_header_b64=serializer.validated_data["file_header_b64"],
            ip_address=get_client_ip(request),
        )
        return Response(
            {
                "document_id": str(version.document_id),
                "version": DocumentVersionSerializer(version).data,
            },
            status=status.HTTP_202_ACCEPTED,
        )


class DocumentDownloadView(APIView):
    """GET /api/v1/documents/{uuid}/download/ — 5-min pre-signed URL when SAFE."""

    permission_classes = [IsAuthenticated]

    def get(self, request: Request, document_id: UUID) -> Response:
        version_id_raw = request.query_params.get("version_id")
        version_id: UUID | None = None
        if version_id_raw:
            try:
                version_id = UUID(version_id_raw)
            except ValueError as exc:
                raise ApplicationError(
                    message="Invalid version_id UUID.",
                    code="INVALID_VERSION_ID",
                    status_code=status.HTTP_400_BAD_REQUEST,
                ) from exc
        payload = services.generate_download_url(
            actor=request.user,
            document_id=document_id,
            version_id=version_id,
            ip_address=get_client_ip(request),
        )
        return Response(payload, status=status.HTTP_200_OK)
