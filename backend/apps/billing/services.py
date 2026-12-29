"""Business logic for billing invoices, TDS-aware payments, aging, and Razorpay webhooks."""
import hashlib
import hmac
import json
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.db.models import F, Sum
from django.db.models.functions import Coalesce
from django.http import Http404
from django.utils import timezone
from rest_framework import status

from apps.accounts.models import User, UserRole
from apps.audit.services import log_audit_event
from apps.clients.models import ClientOrganization
from apps.core.exceptions import ApplicationError

from .models import (
    FeeInvoice,
    InvoiceStatus,
    PaymentMode,
    PaymentRecord,
    PaymentWebhookEvent,
    WebhookStatus,
)
from .selectors import BILLING_ADMIN_ROLES, get_accessible_invoices, get_invoice_for_actor
from .tasks import process_payment_webhook


def _require_billing_writer(actor: User) -> None:
    if actor.role not in BILLING_ADMIN_ROLES:
        raise ApplicationError(
            message="Only Managing Partners, Partners, or Billing Admins can modify billing records.",
            code="PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )


def _generate_invoice_number(fy: str) -> str:
    # TODO(CA-VALIDATION): Replace with sequential firm FY numbering series validated by CA.
    return f"INV-{fy}-{uuid.uuid4().hex[:8].upper()}"


def _recompute_invoice_status(invoice: FeeInvoice) -> str:
    """Recalculate invoice status from aggregate amount_received + tds_deducted."""
    totals = PaymentRecord.objects.filter(invoice=invoice).aggregate(
        settled=Coalesce(
            Sum(F("amount_received") + F("tds_deducted")),
            Decimal("0.00"),
        )
    )
    settled: Decimal = totals["settled"]
    if settled >= invoice.total_amount:
        new_status = InvoiceStatus.PAID
    elif settled > Decimal("0.00"):
        new_status = InvoiceStatus.PARTIALLY_PAID
    else:
        new_status = invoice.status

    if new_status != invoice.status:
        invoice.status = new_status
        invoice.save(update_fields=["status", "updated_at"])
    return invoice.status


@transaction.atomic
def create_invoice(
    *,
    actor: User,
    data: dict[str, Any],
    ip_address: str | None = None,
) -> FeeInvoice:
    """Create a FeeInvoice using Decimal arithmetic."""
    _require_billing_writer(actor)

    client_org = ClientOrganization.objects.filter(id=data["client_org"]).first()
    if client_org is None:
        raise Http404("Client organization not found.")

    subtotal: Decimal = data["subtotal"]
    tax_amount: Decimal = data.get("tax_amount", Decimal("0.00"))
    total_amount = (subtotal + tax_amount).quantize(Decimal("0.01"))
    invoice_no = data.get("invoice_no", "").strip() or _generate_invoice_number(data["fy"])

    invoice = FeeInvoice.objects.create(
        client_org=client_org,
        invoice_no=invoice_no,
        billing_type=data["billing_type"],
        fy=data["fy"].strip(),
        issue_date=data["issue_date"],
        due_date=data["due_date"],
        subtotal=subtotal,
        tax_amount=tax_amount,
        total_amount=total_amount,
        status=InvoiceStatus.DRAFT,
        sac_code=data.get("sac_code", "").strip(),
        line_items_json=data.get("line_items_json", []),
    )

    log_audit_event(
        actor=actor,
        action="FEE_INVOICE_CREATED",
        target_type="FeeInvoice",
        target_id=invoice.id,
        client_org_id=client_org.id,
        ip_address=ip_address,
        diff_json={
            "invoice_no": invoice.invoice_no,
            "total_amount": str(invoice.total_amount),
            "sac_code": invoice.sac_code,
        },
    )
    return invoice


@transaction.atomic
def update_invoice(
    *,
    actor: User,
    invoice_id: str | UUID,
    data: dict[str, Any],
    ip_address: str | None = None,
) -> FeeInvoice:
    """Update a DRAFT FeeInvoice."""
    _require_billing_writer(actor)
    invoice = get_invoice_for_actor(user=actor, invoice_id=invoice_id)
    if invoice is None:
        raise Http404("Invoice not found.")

    if invoice.status != InvoiceStatus.DRAFT:
        raise ApplicationError(
            message="Only DRAFT invoices can be edited directly.",
            code="INVOICE_NOT_EDITABLE",
            status_code=status.HTTP_409_CONFLICT,
        )

    for field in ("billing_type", "fy", "issue_date", "due_date", "sac_code", "line_items_json"):
        if field in data:
            setattr(invoice, field, data[field])

    if "subtotal" in data:
        invoice.subtotal = data["subtotal"]
    if "tax_amount" in data:
        invoice.tax_amount = data["tax_amount"]
    invoice.total_amount = (invoice.subtotal + invoice.tax_amount).quantize(Decimal("0.01"))
    invoice.save()

    log_audit_event(
        actor=actor,
        action="FEE_INVOICE_UPDATED",
        target_type="FeeInvoice",
        target_id=invoice.id,
        client_org_id=invoice.client_org_id,
        ip_address=ip_address,
        diff_json={"invoice_no": invoice.invoice_no, "total_amount": str(invoice.total_amount)},
    )
    return invoice


@transaction.atomic
def soft_delete_invoice(
    *,
    actor: User,
    invoice_id: str | UUID,
    ip_address: str | None = None,
) -> None:
    """Soft-delete a FeeInvoice (never hard-delete financial records)."""
    _require_billing_writer(actor)
    invoice = get_invoice_for_actor(user=actor, invoice_id=invoice_id)
    if invoice is None:
        raise Http404("Invoice not found.")

    invoice.delete()
    log_audit_event(
        actor=actor,
        action="FEE_INVOICE_SOFT_DELETED",
        target_type="FeeInvoice",
        target_id=invoice.id,
        client_org_id=invoice.client_org_id,
        ip_address=ip_address,
        diff_json={"invoice_no": invoice.invoice_no},
    )


@transaction.atomic
def send_invoice(
    *,
    actor: User,
    invoice_id: str | UUID,
    ip_address: str | None = None,
) -> FeeInvoice:
    """Mark a DRAFT invoice as SENT."""
    _require_billing_writer(actor)
    invoice = get_invoice_for_actor(user=actor, invoice_id=invoice_id)
    if invoice is None:
        raise Http404("Invoice not found.")

    if invoice.status != InvoiceStatus.DRAFT:
        raise ApplicationError(
            message=f"Cannot send invoice in status '{invoice.status}'.",
            code="INVALID_INVOICE_TRANSITION",
            status_code=status.HTTP_409_CONFLICT,
        )

    invoice.status = InvoiceStatus.SENT
    invoice.sent_at = timezone.now()
    invoice.save(update_fields=["status", "sent_at", "updated_at"])

    log_audit_event(
        actor=actor,
        action="FEE_INVOICE_SENT",
        target_type="FeeInvoice",
        target_id=invoice.id,
        client_org_id=invoice.client_org_id,
        ip_address=ip_address,
        diff_json={"invoice_no": invoice.invoice_no, "total_amount": str(invoice.total_amount)},
    )
    return invoice


@transaction.atomic
def record_payment(
    *,
    actor: User,
    invoice_id: str | UUID,
    amount_received: Decimal,
    tds_deducted: Decimal = Decimal("0.00"),
    payment_mode: str = PaymentMode.NEFT_RTGS,
    reference_no: str = "",
    paid_at: datetime | None = None,
    notes: str = "",
    ip_address: str | None = None,
) -> tuple[PaymentRecord, FeeInvoice]:
    """Record a manual payment + TDS deduction and update FeeInvoice.status atomically."""
    _require_billing_writer(actor)

    invoice = (
        FeeInvoice.objects.select_for_update()
        .filter(id=invoice_id)
        .first()
    )
    if invoice is None:
        raise Http404("Invoice not found.")

    if invoice.status == InvoiceStatus.VOID:
        raise ApplicationError(
            message="Cannot record payment against a VOID invoice.",
            code="INVOICE_VOID",
            status_code=status.HTTP_409_CONFLICT,
        )

    if (amount_received + tds_deducted) <= Decimal("0.00"):
        raise ApplicationError(
            message="Combined amount_received and tds_deducted must be greater than 0.00.",
            code="INVALID_PAYMENT_AMOUNT",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    payment = PaymentRecord.objects.create(
        invoice=invoice,
        amount_received=amount_received,
        tds_deducted=tds_deducted,
        payment_mode=payment_mode,
        reference_no=reference_no.strip(),
        paid_at=paid_at or timezone.now(),
        recorded_by=actor,
        notes=notes.strip(),
    )
    new_status = _recompute_invoice_status(invoice)

    log_audit_event(
        actor=actor,
        action="PAYMENT_RECORDED",
        target_type="PaymentRecord",
        target_id=payment.id,
        client_org_id=invoice.client_org_id,
        ip_address=ip_address,
        diff_json={
            "invoice_id": str(invoice.id),
            "invoice_no": invoice.invoice_no,
            "amount_received": str(amount_received),
            "tds_deducted": str(tds_deducted),
            "invoice_status": new_status,
        },
    )
    return payment, invoice


@transaction.atomic
def apply_gateway_payment_from_webhook(*, webhook_event: PaymentWebhookEvent) -> str:
    """Process a verified Razorpay webhook event idempotently (converting paise to INR Decimal)."""
    payload = webhook_event.payload_json or {}
    event_type = webhook_event.event_type

    if event_type not in {"payment.captured", "order.paid"}:
        webhook_event.status = WebhookStatus.IGNORED
        webhook_event.processed_at = timezone.now()
        webhook_event.save(update_fields=["status", "processed_at", "updated_at"])
        return WebhookStatus.IGNORED

    payment_entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
    notes = payment_entity.get("notes") or {}
    invoice_id = notes.get("invoice_id")
    invoice_no = notes.get("invoice_no")
    payment_ref = str(payment_entity.get("id") or webhook_event.event_id)
    amount_paise = payment_entity.get("amount")

    if amount_paise is None:
        webhook_event.status = WebhookStatus.FAILED
        webhook_event.error_message = "Missing payment.entity.amount in webhook payload."
        webhook_event.save(update_fields=["status", "error_message", "updated_at"])
        return WebhookStatus.FAILED

    amount_rupees = (Decimal(str(amount_paise)) / Decimal("100")).quantize(Decimal("0.01"))

    invoice_qs = FeeInvoice.objects.select_for_update()
    invoice = None
    if invoice_id:
        invoice = invoice_qs.filter(id=invoice_id).first()
    elif invoice_no:
        invoice = invoice_qs.filter(invoice_no=invoice_no).first()

    if invoice is None:
        webhook_event.status = WebhookStatus.FAILED
        webhook_event.error_message = "Target FeeInvoice not found for webhook payload."
        webhook_event.save(update_fields=["status", "error_message", "updated_at"])
        return WebhookStatus.FAILED

    if not PaymentRecord.objects.filter(invoice=invoice, reference_no=payment_ref).exists():
        PaymentRecord.objects.create(
            invoice=invoice,
            amount_received=amount_rupees,
            tds_deducted=Decimal("0.00"),
            payment_mode=PaymentMode.RAZORPAY,
            reference_no=payment_ref,
            paid_at=timezone.now(),
            notes=f"Razorpay webhook event {webhook_event.event_id}",
        )
        _recompute_invoice_status(invoice)

    webhook_event.status = WebhookStatus.PROCESSED
    webhook_event.processed_at = timezone.now()
    webhook_event.save(update_fields=["status", "processed_at", "updated_at"])

    log_audit_event(
        actor=None,
        action="PAYMENT_WEBHOOK_PROCESSED",
        target_type="PaymentWebhookEvent",
        target_id=webhook_event.id,
        client_org_id=invoice.client_org_id,
        diff_json={
            "event_id": webhook_event.event_id,
            "invoice_id": str(invoice.id),
            "amount_received": str(amount_rupees),
            "invoice_status": invoice.status,
        },
    )
    return WebhookStatus.PROCESSED


def verify_and_ingest_razorpay_webhook(
    *,
    raw_body: bytes,
    signature: str,
    event_id: str,
    ip_address: str | None = None,
) -> dict[str, str]:
    """
    Verify X-Razorpay-Signature with constant-time HMAC-SHA256 BEFORE JSON parsing,
    deduplicate via event_id, persist PaymentWebhookEvent, and queue Celery processing.
    """
    secret = settings.RAZORPAY_WEBHOOK_SECRET.encode("utf-8")
    expected_sig = hmac.new(secret, raw_body, hashlib.sha256).hexdigest()

    if not signature or not hmac.compare_digest(expected_sig, signature.strip()):
        raise ApplicationError(
            message="Invalid webhook signature.",
            code="INVALID_WEBHOOK_SIGNATURE",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    if not event_id.strip():
        raise ApplicationError(
            message="Missing X-Razorpay-Event-Id header.",
            code="MISSING_EVENT_ID",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ApplicationError(
            message="Malformed JSON payload.",
            code="INVALID_JSON",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    with transaction.atomic():
        webhook_event, created = PaymentWebhookEvent.objects.get_or_create(
            event_id=event_id.strip(),
            defaults={
                "provider": "razorpay",
                "event_type": str(payload.get("event", "")),
                "payload_json": payload,
                "status": WebhookStatus.RECEIVED,
            },
        )
        if not created:
            return {"status": "duplicate_ignored", "event_id": webhook_event.event_id}

        log_audit_event(
            actor=None,
            action="PAYMENT_WEBHOOK_RECEIVED",
            target_type="PaymentWebhookEvent",
            target_id=webhook_event.id,
            ip_address=ip_address,
            diff_json={"event_id": webhook_event.event_id, "event_type": webhook_event.event_type},
        )

        event_uuid_str = str(webhook_event.id)
        transaction.on_commit(lambda: process_payment_webhook.delay(event_uuid_str))

    return {"status": "accepted", "event_id": webhook_event.event_id}


def get_receivables_aging_summary(*, user: User) -> dict[str, Any]:
    """Compute role-scoped receivables aging buckets in exact Decimal precision."""
    if user.role in {UserRole.CLIENT_ACCOUNTANT, UserRole.ARTICLE_ASSISTANT}:
        raise ApplicationError(
            message="You do not have access to billing summaries.",
            code="PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    today = timezone.localdate()
    buckets: dict[str, Decimal] = {
        "current": Decimal("0.00"),
        "days_1_30": Decimal("0.00"),
        "days_31_60": Decimal("0.00"),
        "days_61_90": Decimal("0.00"),
        "days_90_plus": Decimal("0.00"),
    }

    unpaid_invoices = get_accessible_invoices(user=user).filter(
        status__in=[InvoiceStatus.SENT, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.OVERDUE]
    )

    for inv in unpaid_invoices:
        settled = sum(
            (p.amount_received + p.tds_deducted for p in inv.payments.all()),
            Decimal("0.00"),
        )
        balance = max(Decimal("0.00"), inv.total_amount - settled)
        if balance == Decimal("0.00"):
            continue

        days_overdue = (today - inv.due_date).days
        if days_overdue <= 0:
            buckets["current"] += balance
        elif days_overdue <= 30:
            buckets["days_1_30"] += balance
        elif days_overdue <= 60:
            buckets["days_31_60"] += balance
        elif days_overdue <= 90:
            buckets["days_61_90"] += balance
        else:
            buckets["days_90_plus"] += balance

    total_outstanding = sum(buckets.values(), Decimal("0.00"))
    return {
        **{k: f"{v:.2f}" for k, v in buckets.items()},
        "total_outstanding": f"{total_outstanding:.2f}",
    }
