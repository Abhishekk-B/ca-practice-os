"""Tests for public firm profile and rate-limited prospect inquiry endpoint."""
import pytest
from django.core.cache import cache
from django.urls import reverse
from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from apps.clients.models import ClientOrganization, ClientStatus
from apps.public_site.models import FirmProfile
from apps.public_site.throttles import PublicInquiryAnonThrottle


@pytest.mark.django_db
def test_firm_profile_returns_published_db_profile() -> None:
    FirmProfile.objects.create(
        firm_name="Mehta & Associates LLP",
        tagline="Chartered Accountants",
        icai_registration_no="123456W",
        icai_disclaimer="Informational only per ICAI rules.",
        practice_areas_json=["Audit & Assurance", "GST Advisory"],
        office_cities_json=["Mumbai", "Pune"],
        is_published=True,
    )

    client = APIClient()
    resp = client.get(reverse("public_site:firm-profile"))
    assert resp.status_code == 200
    assert resp.data["firm_name"] == "Mehta & Associates LLP"
    assert resp.data["practice_areas"] == ["Audit & Assurance", "GST Advisory"]


@pytest.mark.django_db
def test_public_inquiry_creates_prospect_and_is_rate_limited(monkeypatch: pytest.MonkeyPatch) -> None:
    cache.clear()
    monkeypatch.setitem(PublicInquiryAnonThrottle.THROTTLE_RATES, "public_inquiry", "2/hour")

    client = APIClient()
    url = reverse("public_site:inquiries")
    payload = {
        "organization_name": "Sunrise Exports Pvt Ltd",
        "contact_name": "Vikram Desai",
        "email": "vikram@sunrise.in",
        "phone": "+919820011223",
        "entity_type": "PVT_LTD",
        "notes": "Need annual statutory audit and GST compliance.",
    }

    resp1 = client.post(url, payload, format="json")
    assert resp1.status_code == 201
    assert resp1.data["status"] == ClientStatus.PROSPECT

    prospect = ClientOrganization.objects.get(id=resp1.data["id"])
    assert prospect.status == ClientStatus.PROSPECT
    assert prospect.contacts.filter(email="vikram@sunrise.in", is_primary=True).exists()
    assert AuditLog.objects.filter(
        action="PROSPECT_INQUIRY_SUBMITTED",
        target_id=str(prospect.id),
    ).exists()

    resp2 = client.post(url, payload, format="json")
    assert resp2.status_code == 201

    resp3 = client.post(url, payload, format="json")
    assert resp3.status_code == 429
    assert resp3.data["code"] == "THROTTLED"
