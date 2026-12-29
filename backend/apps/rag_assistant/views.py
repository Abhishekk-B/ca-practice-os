"""Thin DRF view for client-scoped Hybrid RAG Q&A."""
from uuid import UUID

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import get_client_ip

from . import services
from .serializers import AssistantQuerySerializer


class AssistantQueryView(APIView):
    """POST /api/v1/clients/{uuid}/assistant/query/"""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request, client_id: UUID) -> Response:
        serializer = AssistantQuerySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = services.query_client_assistant(
            actor=request.user,
            client_org_id=client_id,
            question=serializer.validated_data["question"],
            top_k=serializer.validated_data["top_k"],
            ip_address=get_client_ip(request),
        )
        return Response(result, status=status.HTTP_200_OK)
