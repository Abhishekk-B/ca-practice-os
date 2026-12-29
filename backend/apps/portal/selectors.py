"""Aggregated read-only selectors for the Client Portal dashboard."""
from decimal import Decimal
from typing import Any

from apps.accounts.models import User, UserRole
from apps.billing.models import InvoiceStatus
from apps.billing.selectors import get_accessible_invoices
from apps.billing.serializers import FeeInvoiceSerializer
from apps.clients.selectors import get_accessible_client_orgs
from apps.compliance.models import ComplianceEventStatus
from apps.compliance.selectors import get_accessible_compliance_events
from apps.compliance.serializers import ComplianceEventSerializer
from apps.documents.models import ScanStatus
from apps.documents.selectors import get_accessible_documents
from apps.services.selectors import get_accessible_subscriptions
from apps.services.serializers import ClientServiceSubscriptionSerializer
from apps.tasks.models import ExternalTaskStatus
from apps.tasks.selectors import get_accessible_tasks
from apps.tasks.serializers import TaskClientSerializer


def get_portal_dashboard_summary(*, user: User) -> dict[str, Any]:
    """
    Build a strictly tenant-scoped dashboard summary for CLIENT_ADMIN / CLIENT_ACCOUNTANT.
    - Tasks expose external_status only (never internal maker-checker state or internal comments).
    - CLIENT_ACCOUNTANT is strictly blocked from FeeInvoice billing visibility.
    """
    orgs = list(get_accessible_client_orgs(user=user))
    subscriptions = list(get_accessible_subscriptions(user=user).filter(is_active=True)[:20])

    all_tasks_qs = get_accessible_tasks(user=user)
    pending_doc_tasks = list(
        all_tasks_qs.filter(external_status=ExternalTaskStatus.DOCUMENTS_PENDING)[:20]
    )
    recent_tasks = list(all_tasks_qs[:20])

    pending_uploads_count = (
        get_accessible_documents(user=user)
        .filter(versions__scan_status__in=[ScanStatus.PENDING, ScanStatus.SCANNING])
        .distinct()
        .count()
    )

    upcoming_compliance = list(
        get_accessible_compliance_events(user=user).filter(
            status__in=[
                ComplianceEventStatus.UPCOMING,
                ComplianceEventStatus.IN_PROGRESS,
                ComplianceEventStatus.OVERDUE,
            ]
        )[:20]
    )

    billing_accessible = user.role == UserRole.CLIENT_ADMIN
    if billing_accessible:
        unpaid_qs = get_accessible_invoices(user=user).filter(
            status__in=[
                InvoiceStatus.SENT,
                InvoiceStatus.PARTIALLY_PAID,
                InvoiceStatus.OVERDUE,
            ]
        )
        unpaid_invoices = list(unpaid_qs[:20])
        unpaid_total = Decimal("0.00")
        for inv in unpaid_invoices:
            settled = sum(
                (p.amount_received + p.tds_deducted for p in inv.payments.all()),
                Decimal("0.00"),
            )
            unpaid_total += max(Decimal("0.00"), inv.total_amount - settled)
        unpaid_invoices_data = FeeInvoiceSerializer(unpaid_invoices, many=True).data
        unpaid_invoices_count = unpaid_qs.count()
    else:
        unpaid_invoices_data = []
        unpaid_invoices_count = 0
        unpaid_total = Decimal("0.00")

    return {
        "organizations": [
            {
                "id": str(org.id),
                "name": org.name,
                "entity_type": org.entity_type,
                "status": org.status,
            }
            for org in orgs
        ],
        "active_services_count": len(subscriptions),
        "active_services": ClientServiceSubscriptionSerializer(subscriptions, many=True).data,
        "pending_document_requests_count": len(pending_doc_tasks),
        "pending_document_requests": TaskClientSerializer(pending_doc_tasks, many=True).data,
        "pending_uploads_count": pending_uploads_count,
        "upcoming_compliance_count": len(upcoming_compliance),
        "upcoming_compliance": ComplianceEventSerializer(upcoming_compliance, many=True).data,
        "tasks": TaskClientSerializer(recent_tasks, many=True).data,
        "billing_accessible": billing_accessible,
        "unpaid_invoices_count": unpaid_invoices_count,
        "unpaid_total": f"{unpaid_total:.2f}",
        "unpaid_invoices": unpaid_invoices_data,
    }
