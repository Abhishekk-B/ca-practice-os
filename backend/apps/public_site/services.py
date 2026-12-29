"""Business logic for public inquiry capture into CRM prospects."""
from typing import Any

from django.db import transaction

from apps.clients.models import ClientOrganization
from apps.clients.services import create_prospect_inquiry


@transaction.atomic
def submit_public_inquiry(
    *,
    data: dict[str, Any],
    ip_address: str | None = None,
) -> ClientOrganization:
    """Create a PROSPECT ClientOrganization from a public website inquiry."""
    # TODO(CA-VALIDATION): Verify lead-capture consent & disclaimer wording per ICAI rules.
    return create_prospect_inquiry(
        organization_name=data["organization_name"],
        contact_name=data["contact_name"],
        email=data["email"],
        phone=data.get("phone", ""),
        entity_type=data["entity_type"],
        notes=data.get("notes", ""),
        ip_address=ip_address,
    )
