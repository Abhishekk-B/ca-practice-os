"""Thin DRF views for GST reconciliation runs and discrepancy exports."""
from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsCAStaff
from apps.audit.services import get_client_ip

from . import selectors, services
from .models import GSTReconRun
from .serializers import CreateGSTReconRunSerializer, GSTReconRunSerializer


class GSTReconRunStartView(APIView):
    """POST /api/v1/clients/{uuid}/gst-recon/runs/ (202 Accepted)."""

    permission_classes = [IsCAStaff]

    def post(self, request: Request, client_id: UUID) -> Response:
        serializer = CreateGSTReconRunSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        books_file = request.FILES.get("books_file")
        portal_file = request.FILES.get("portal_file")

        run = services.initiate_gst_recon_run(
            actor=request.user,
            client_org_id=client_id,
            period=serializer.validated_data["period"],
            tolerance_amount=serializer.validated_data["tolerance_amount"],
            books_file_bytes=books_file.read() if books_file else None,
            books_filename=books_file.name if books_file else "",
            books_rows=serializer.validated_data.get("books_rows"),
            portal_file_bytes=portal_file.read() if portal_file else None,
            portal_filename=portal_file.name if portal_file else "",
            portal_rows=serializer.validated_data.get("portal_rows"),
            ip_address=get_client_ip(request),
        )
        return Response(GSTReconRunSerializer(run).data, status=status.HTTP_202_ACCEPTED)


class GSTReconRunViewSet(viewsets.ReadOnlyModelViewSet):
    """Role-scoped GSTReconRun retrieval and CSV/XLSX discrepancy export."""

    serializer_class = GSTReconRunSerializer
    permission_classes = [IsCAStaff]
    filterset_fields = ["client_org", "period", "status"]

    def get_queryset(self) -> QuerySet[GSTReconRun]:
        return selectors.get_accessible_recon_runs(user=self.request.user)

    @action(detail=True, methods=["get"], url_path="export")
    def export(self, request: Request, pk: UUID | None = None) -> HttpResponse:
        fmt = request.query_params.get("export_format") or request.query_params.get("format") or "csv"
        content, content_type, filename = services.export_recon_discrepancies(
            actor=request.user,
            run_id=pk,
            export_format=fmt,
            ip_address=get_client_ip(request),
        )
        response = HttpResponse(content, content_type=content_type)
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response
