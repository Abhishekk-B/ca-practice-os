"""Tests for 2-step document upload, async ClamAV scan, safe download, and IDOR isolation."""
import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.clients.models import ClientContact, ClientOrganization, EntityType, StaffClientAssignment
from apps.documents.models import Document, DocumentCategory, DocumentVersion, ScanStatus
from apps.documents.tasks import scan_document_version


@pytest.mark.django_db
def test_two_step_upload_scan_and_safe_download(django_capture_on_commit_callbacks) -> None:
    partner = User.objects.create_user(
        email="partner@firm.in", password="Password123!", full_name="Partner", role=UserRole.PARTNER
    )
    client_a = User.objects.create_user(
        email="owner@clienta.in", password="Password123!", full_name="Owner A", role=UserRole.CLIENT_ADMIN
    )
    org_a = ClientOrganization.objects.create(name="Alpha Mfg", entity_type=EntityType.PVT_LTD)
    ClientContact.objects.create(
        client_org=org_a, user=client_a, full_name="Owner A", email="owner@clienta.in", is_primary=True
    )
    StaffClientAssignment.objects.create(client_org=org_a, staff_user=partner)

    api = APIClient()
    api.force_authenticate(user=client_a)

    # Step 1: Request pre-signed upload URL
    step1_resp = api.post(
        reverse("documents:client-document-upload-url", args=[org_a.id]),
        {
            "fy": "2025-26",
            "category": DocumentCategory.GST,
            "title": "GSTR-3B April",
            "filename": "gstr3b_apr.pdf",
            "content_type": "application/pdf",
            "file_size_bytes": 20480,
        },
        format="json",
    )
    assert step1_resp.status_code == 201
    doc_id = step1_resp.data["document_id"]
    version_id = step1_resp.data["version"]["id"]
    assert "quarantine/" in step1_resp.data["upload_url"]
    assert step1_resp.data["expires_in"] == 300
    assert step1_resp.data["version"]["scan_status"] == ScanStatus.PENDING

    # Download blocked while PENDING
    blocked_dl = api.get(reverse("documents:document-download", args=[doc_id]))
    assert blocked_dl.status_code == 403
    assert blocked_dl.data["code"] == "DOCUMENT_NOT_SAFE"

    # Step 2: Confirm upload; capture on_commit to execute Celery task eagerly
    with django_capture_on_commit_callbacks(execute=True):
        step2_resp = api.post(
            reverse("documents:document-confirm-upload", args=[doc_id]),
            {"version_id": version_id, "sha256_hash": "a" * 64},
            format="json",
        )
    assert step2_resp.status_code == 202

    version = DocumentVersion.objects.get(id=version_id)
    assert version.scan_status == ScanStatus.SAFE
    assert AuditLog.objects.filter(action="DOCUMENT_SCAN_COMPLETED", target_id=str(version.id)).exists()

    # Download succeeds once SAFE, with <= 300s expiry and attachment disposition
    dl_resp = api.get(reverse("documents:document-download", args=[doc_id]))
    assert dl_resp.status_code == 200
    assert dl_resp.data["expires_in"] <= 300
    assert "attachment" in dl_resp.data["download_url"]
    assert AuditLog.objects.filter(action="DOCUMENT_DOWNLOADED", target_id=str(version.id)).exists()


@pytest.mark.django_db
def test_infected_document_cannot_be_downloaded() -> None:
    partner = User.objects.create_user(
        email="partner@firm.in", password="Password123!", full_name="Partner", role=UserRole.PARTNER
    )
    org = ClientOrganization.objects.create(name="Test Co", entity_type=EntityType.PVT_LTD)
    doc = Document.objects.create(client_org=org, fy="2025-26", title="Malicious PDF", created_by=partner)
    ver = DocumentVersion.objects.create(
        document=doc,
        s3_key="quarantine/test/eicar.pdf",
        original_filename="eicar_test.pdf",
        content_type="application/pdf",
        uploaded_by=partner,
    )

    verdict = scan_document_version(str(ver.id))
    assert verdict == ScanStatus.INFECTED

    api = APIClient()
    api.force_authenticate(user=partner)
    dl_resp = api.get(reverse("documents:document-download", args=[doc.id]))
    assert dl_resp.status_code == 403
    assert dl_resp.data["code"] == "DOCUMENT_NOT_SAFE"


@pytest.mark.django_db
def test_document_idor_isolation_between_clients_and_unassigned_staff() -> None:
    client_a = User.objects.create_user(
        email="a@clienta.in", password="Password123!", full_name="Client A", role=UserRole.CLIENT_ADMIN
    )
    client_b = User.objects.create_user(
        email="b@clientb.in", password="Password123!", full_name="Client B", role=UserRole.CLIENT_ADMIN
    )
    unassigned_staff = User.objects.create_user(
        email="article@firm.in",
        password="Password123!",
        full_name="Unassigned Article",
        role=UserRole.ARTICLE_ASSISTANT,
    )

    org_a = ClientOrganization.objects.create(name="Org A", entity_type=EntityType.PVT_LTD)
    org_b = ClientOrganization.objects.create(name="Org B", entity_type=EntityType.PVT_LTD)
    ClientContact.objects.create(
        client_org=org_a, user=client_a, full_name="A", email="a@clienta.in", is_primary=True
    )
    ClientContact.objects.create(
        client_org=org_b, user=client_b, full_name="B", email="b@clientb.in", is_primary=True
    )

    doc_a = Document.objects.create(client_org=org_a, fy="2025-26", title="Doc A", created_by=client_a)
    doc_b = Document.objects.create(client_org=org_b, fy="2025-26", title="Doc B", created_by=client_b)
    DocumentVersion.objects.create(
        document=doc_b,
        s3_key="quarantine/orgb/doc_b.pdf",
        original_filename="doc_b.pdf",
        content_type="application/pdf",
        scan_status=ScanStatus.SAFE,
        uploaded_by=client_b,
    )

    api = APIClient()
    api.force_authenticate(user=client_a)

    # Client A list shows only doc_a
    list_resp = api.get(reverse("documents:document-list"))
    assert list_resp.status_code == 200
    assert [d["id"] for d in list_resp.data["results"]] == [str(doc_a.id)]

    # Client A gets 404 on Client B upload, detail, confirm, and download
    assert api.post(
        reverse("documents:client-document-upload-url", args=[org_b.id]),
        {
            "fy": "2025-26",
            "category": DocumentCategory.KYC,
            "title": "Intrusion",
            "filename": "x.pdf",
            "content_type": "application/pdf",
        },
        format="json",
    ).status_code == 404
    assert api.get(reverse("documents:document-detail", args=[doc_b.id])).status_code == 404
    assert api.post(reverse("documents:document-confirm-upload", args=[doc_b.id]), {}, format="json").status_code == 404
    assert api.get(reverse("documents:document-download", args=[doc_b.id])).status_code == 404

    # Client A cannot soft-delete even doc_a
    assert api.delete(reverse("documents:document-detail", args=[doc_a.id])).status_code == 403

    # Unassigned staff gets 404 on doc_b as well
    api.force_authenticate(user=unassigned_staff)
    assert api.get(reverse("documents:document-detail", args=[doc_b.id])).status_code == 404
    assert api.get(reverse("documents:document-download", args=[doc_b.id])).status_code == 404
