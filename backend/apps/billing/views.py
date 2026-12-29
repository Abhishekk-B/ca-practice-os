"""Thin DRF ViewSets and webhook intake view for billing."""
from django.db.models import QuerySet
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import get_client_ip

from . import selectors, services
from .models import FeeInvoice
from .permissions import BillingInvoicePermission, BillingWritePermission
from .serializers import (
    FeeInvoiceSerializer,
    FeeInvoiceWriteSerializer,
    PaymentRecordSerializer,
    RecordPaymentSerializer,
)


class FeeInvoiceViewSet(viewsets.ModelViewSet):
    """Role-scoped FeeInvoice CRUD plus send and record-payment actions."""

    serializer_class = FeeInvoiceSerializer
    permission_classes = [BillingInvoicePermission]
    filterset_fields = ["client_org", "status", "billing_type", "fy"]
    ordering_fields = ["issue_date", "due_date", "total_amount", "created_at"]

    def get_queryset(self) -> QuerySet[FeeInvoice]:
        return selectors.get_accessible_invoices(user=self.request.user)

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = FeeInvoiceWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invoice = services.create_invoice(
            actor=request.user,
            data=serializer.validated_data,
            ip_address=get_client_ip(request),
        )
        return Response(FeeInvoiceSerializer(invoice).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request: Request, *args, **kwargs) -> Response:
        instance = self.get_object()
        serializer = FeeInvoiceWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = services.update_invoice(
            actor=request.user,
            invoice_id=instance.id,
            data=serializer.validated_data,
            ip_address=get_client_ip(request),
        )
        return Response(FeeInvoiceSerializer(updated).data, status=status.HTTP_200_OK)

    def update(self, request: Request, *args, **kwargs) -> Response:
        return self.partial_update(request, *args, **kwargs)

    def destroy(self, request: Request, *args, **kwargs) -> Response:
        instance = self.get_object()
        services.soft_delete_invoice(
            actor=request.user,
            invoice_id=instance.id,
            ip_address=get_client_ip(request),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], permission_classes=[BillingWritePermission], url_path="send")
    def send(self, request: Request, pk=None) -> Response:
        invoice = services.send_invoice(
            actor=request.user,
            invoice_id=pk,
            ip_address=get_client_ip(request),
        )
        return Response(FeeInvoiceSerializer(invoice).data, status=status.HTTP_200_OK)

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[BillingWritePermission],
        url_path="record-payment",
    )
    def record_payment(self, request: Request, pk=None) -> Response:
        serializer = RecordPaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment, invoice = services.record_payment(
            actor=request.user,
            invoice_id=pk,
            amount_received=serializer.validated_data["amount_received"],
            tds_deducted=serializer.validated_data["tds_deducted"],
            payment_mode=serializer.validated_data["payment_mode"],
            reference_no=serializer.validated_data["reference_no"],
            paid_at=serializer.validated_data["paid_at"],
            notes=serializer.validated_data["notes"],
            ip_address=get_client_ip(request),
        )
        return Response(
            {
                "payment": PaymentRecordSerializer(payment).data,
                "invoice": FeeInvoiceSerializer(invoice).data,
            },
            status=status.HTTP_201_CREATED,
        )


class ReceivablesAgingSummaryView(APIView):
    """GET /api/v1/billing/aging-summary/"""

    permission_classes = [BillingInvoicePermission]

    def get(self, request: Request) -> Response:
        summary = services.get_receivables_aging_summary(user=request.user)
        return Response(summary, status=status.HTTP_200_OK)


class PaymentWebhookView(APIView):
    """
    POST /api/v1/billing/webhooks/payment/
    Verifies X-Razorpay-Signature over raw request.body before JSON parsing.
    """

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request: Request) -> Response:
        raw_body = request._request.body
        signature = request.headers.get("X-Razorpay-Signature", "")
        event_id = request.headers.get("X-Razorpay-Event-Id", "")
        result = services.verify_and_ingest_razorpay_webhook(
            raw_body=raw_body,
            signature=signature,
            event_id=event_id,
            ip_address=get_client_ip(request),
        )
        return Response(result, status=status.HTTP_200_OK)
