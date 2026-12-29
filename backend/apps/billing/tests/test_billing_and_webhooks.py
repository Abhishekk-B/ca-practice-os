"""Tests for billing invoices, TDS + partial payments, aging, webhooks, and IDOR isolation."""
import hashlib
import hmac
import json
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.conf import settings
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.billing.models import (
    BillingType,
    FeeInvoice,
    InvoiceStatus,
    PaymentRecord,
    PaymentWebhookEvent,
    WebhookStatus,
)
from apps.clients.models import ClientContact, ClientOrganization, EntityType


def _sign_razorpay_payload(raw_body: bytes) -> str:
    secret = settings.RAZORPAY_WEBHOOK_SECRET.encode("utf-8")
    return hmac.new(secret, raw_body, hashlib.sha256).hexdigest()


@pytest.mark.django_db
def test_tds_and_partial_payment_transitions_and_aging() -> None:
    billing_admin = User.objects.create_user(
        email="billing@firm.in",
        password="Password123!",
        full_name="Billing Admin",
        role=UserRole.BILLING_ADMIN,
    )
    article = User.objects.create_user(
        email="article@firm.in",
        password="Password123!",
        full_name="Article",
        role=UserRole.ARTICLE_ASSISTANT,
    )
    org = ClientOrganization.objects.create(name="Alpha Mfg", entity_type=EntityType.PVT_LTD)

    api = APIClient()
    api.force_authenticate(user=billing_admin)

    today = date.today()
    create_resp = api.post(
        reverse("billing:fee-invoice-list"),
        {
            "client_org": str(org.id),
            "billing_type": BillingType.RETAINER,
            "fy": "2026-27",
            "issue_date": str(today - timedelta(days=40)),
            "due_date": str(today - timedelta(days=15)),
            "subtotal": "10000.00",
            "tax_amount": "1800.00",
            "sac_code": "998221",
        },
        format="json",
    )
    assert create_resp.status_code == 201
    invoice_id = create_resp.data["id"]
    assert create_resp.data["total_amount"] == "11800.00"
    assert create_resp.data["status"] == InvoiceStatus.DRAFT

    # Send invoice
    send_resp = api.post(reverse("billing:fee-invoice-send", args=[invoice_id]))
    assert send_resp.status_code == 200
    assert send_resp.data["status"] == InvoiceStatus.SENT

    # Article Assistant cannot record payments (403)
    api.force_authenticate(user=article)
    assert api.post(
        reverse("billing:fee-invoice-record-payment", args=[invoice_id]),
        {"amount_received": "1000.00"},
        format="json",
    ).status_code == 403

    # Partial payment + TDS -> PARTIALLY_PAID
    api.force_authenticate(user=billing_admin)
    pay1 = api.post(
        reverse("billing:fee-invoice-record-payment", args=[invoice_id]),
        {
            "amount_received": "5000.00",
            "tds_deducted": "1000.00",
            "payment_mode": "NEFT_RTGS",
            "reference_no": "UTR123",
        },
        format="json",
    )
    assert pay1.status_code == 201
    assert pay1.data["invoice"]["status"] == InvoiceStatus.PARTIALLY_PAID
    assert pay1.data["invoice"]["amount_settled"] == "6000.00"
    assert pay1.data["invoice"]["balance_due"] == "5800.00"

    # Aging summary reflects 1-30 day bucket balance of 5800.00
    aging_resp = api.get(reverse("billing:aging-summary"))
    assert aging_resp.status_code == 200
    assert aging_resp.data["days_1_30"] == "5800.00"
    assert aging_resp.data["total_outstanding"] == "5800.00"

    # Final payment settles remaining 5800.00 -> PAID
    pay2 = api.post(
        reverse("billing:fee-invoice-record-payment", args=[invoice_id]),
        {"amount_received": "5800.00", "tds_deducted": "0.00", "reference_no": "UTR456"},
        format="json",
    )
    assert pay2.status_code == 201
    assert pay2.data["invoice"]["status"] == InvoiceStatus.PAID
    assert pay2.data["invoice"]["balance_due"] == "0.00"
    assert AuditLog.objects.filter(action="PAYMENT_RECORDED").count() == 2


@pytest.mark.django_db
def test_webhook_rejects_one_byte_tampered_signature_and_deduplicates_valid_events(
    django_capture_on_commit_callbacks,
) -> None:
    org = ClientOrganization.objects.create(name="Beta Traders", entity_type=EntityType.LLP)
    invoice = FeeInvoice.objects.create(
        client_org=org,
        invoice_no="INV-2026-0001",
        billing_type=BillingType.MILESTONE,
        fy="2026-27",
        issue_date=date.today(),
        due_date=date.today() + timedelta(days=15),
        subtotal=Decimal("10000.00"),
        tax_amount=Decimal("1800.00"),
        total_amount=Decimal("11800.00"),
        status=InvoiceStatus.SENT,
    )

    payload = {
        "event": "payment.captured",
        "payload": {
            "payment": {
                "entity": {
                    "id": "pay_RzpTest999",
                    "amount": 1180000,  # paise = Rs 11,800.00
                    "notes": {"invoice_id": str(invoice.id)},
                }
            }
        },
    }
    raw_body = json.dumps(payload).encode("utf-8")
    valid_sig = _sign_razorpay_payload(raw_body)

    # Flip 1 character in the HMAC signature
    last_char = "0" if valid_sig[-1] != "0" else "1"
    tampered_sig = valid_sig[:-1] + last_char

    client = APIClient()
    url = reverse("billing:payment-webhook")

    bad_resp = client.post(
        url,
        data=raw_body,
        content_type="application/json",
        HTTP_X_RAZORPAY_SIGNATURE=tampered_sig,
        HTTP_X_RAZORPAY_EVENT_ID="evt_tampered_1",
    )
    assert bad_resp.status_code == 401
    assert bad_resp.data["code"] == "INVALID_WEBHOOK_SIGNATURE"
    assert PaymentWebhookEvent.objects.count() == 0

    # Valid webhook executes Celery task and settles invoice in Decimal rupees
    with django_capture_on_commit_callbacks(execute=True):
        ok_resp = client.post(
            url,
            data=raw_body,
            content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE=valid_sig,
            HTTP_X_RAZORPAY_EVENT_ID="evt_valid_1",
        )
    assert ok_resp.status_code == 200
    assert ok_resp.data["status"] == "accepted"

    invoice.refresh_from_db()
    assert invoice.status == InvoiceStatus.PAID
    assert PaymentRecord.objects.filter(invoice=invoice, amount_received=Decimal("11800.00")).count() == 1
    assert PaymentWebhookEvent.objects.get(event_id="evt_valid_1").status == WebhookStatus.PROCESSED

    # Duplicate event_id is ignored idempotently without creating another PaymentRecord
    dup_resp = client.post(
        url,
        data=raw_body,
        content_type="application/json",
        HTTP_X_RAZORPAY_SIGNATURE=valid_sig,
        HTTP_X_RAZORPAY_EVENT_ID="evt_valid_1",
    )
    assert dup_resp.status_code == 200
    assert dup_resp.data["status"] == "duplicate_ignored"
    assert PaymentRecord.objects.filter(invoice=invoice).count() == 1


@pytest.mark.django_db
def test_billing_idor_and_client_accountant_restriction() -> None:
    client_a_admin = User.objects.create_user(
        email="admin@clienta.in", password="Password123!", full_name="Admin A", role=UserRole.CLIENT_ADMIN
    )
    client_a_accountant = User.objects.create_user(
        email="acc@clienta.in",
        password="Password123!",
        full_name="Acc A",
        role=UserRole.CLIENT_ACCOUNTANT,
    )
    org_a = ClientOrganization.objects.create(name="Org A", entity_type=EntityType.PVT_LTD)
    org_b = ClientOrganization.objects.create(name="Org B", entity_type=EntityType.PVT_LTD)
    ClientContact.objects.create(
        client_org=org_a, user=client_a_admin, full_name="Admin A", email="admin@clienta.in", is_primary=True
    )
    ClientContact.objects.create(
        client_org=org_a, user=client_a_accountant, full_name="Acc A", email="acc@clienta.in"
    )

    inv_a = FeeInvoice.objects.create(
        client_org=org_a,
        invoice_no="INV-A-01",
        fy="2026-27",
        issue_date=date.today(),
        due_date=date.today() + timedelta(days=7),
        subtotal=Decimal("5000.00"),
        tax_amount=Decimal("900.00"),
        total_amount=Decimal("5900.00"),
        status=InvoiceStatus.SENT,
    )
    inv_b = FeeInvoice.objects.create(
        client_org=org_b,
        invoice_no="INV-B-01",
        fy="2026-27",
        issue_date=date.today(),
        due_date=date.today() + timedelta(days=7),
        subtotal=Decimal("8000.00"),
        tax_amount=Decimal("1440.00"),
        total_amount=Decimal("9440.00"),
        status=InvoiceStatus.SENT,
    )

    api = APIClient()

    # CLIENT_ADMIN sees inv_a, gets 404 on inv_b, and cannot record payment (403)
    api.force_authenticate(user=client_a_admin)
    list_resp = api.get(reverse("billing:fee-invoice-list"))
    assert list_resp.status_code == 200
    assert [row["id"] for row in list_resp.data["results"]] == [str(inv_a.id)]
    assert api.get(reverse("billing:fee-invoice-detail", args=[inv_b.id])).status_code == 404
    assert api.post(
        reverse("billing:fee-invoice-record-payment", args=[inv_a.id]),
        {"amount_received": "5900.00"},
        format="json",
    ).status_code == 403

    # CLIENT_ACCOUNTANT is completely blocked from viewing/paying FeeInvoices or aging summary
    api.force_authenticate(user=client_a_accountant)
    assert api.get(reverse("billing:fee-invoice-list")).status_code == 403
    assert api.get(reverse("billing:fee-invoice-detail", args=[inv_a.id])).status_code == 403
    assert api.get(reverse("billing:aging-summary")).status_code == 403
    assert api.post(
        reverse("billing:fee-invoice-record-payment", args=[inv_a.id]),
        {"amount_received": "5900.00"},
        format="json",
    ).status_code == 403
