"""Role-scoped document selectors enforcing strict tenant/client isolation."""
from uuid import UUID

from django.db.models import QuerySet

from apps.accounts.models import User
from apps.clients.selectors import get_accessible_client_orgs

from .models import Document, DocumentVersion


def get_accessible_documents(*, user: User) -> QuerySet[Document]:
    """Return Documents strictly scoped to ClientOrganizations accessible by user."""
    accessible_orgs = get_accessible_client_orgs(user=user)
    return (
        Document.objects.select_related("client_org", "created_by")
        .prefetch_related("versions")
        .filter(client_org__in=accessible_orgs)
    )


def get_document_for_actor(*, user: User, document_id: str | UUID) -> Document | None:
    """Return a single Document only if the actor has access to its client_org."""
    return get_accessible_documents(user=user).filter(id=document_id).first()


def get_document_version_for_actor(
    *,
    user: User,
    document_id: str | UUID,
    version_id: str | UUID | None = None,
) -> DocumentVersion | None:
    """Return the specified or latest active DocumentVersion for an authorized actor."""
    document = get_document_for_actor(user=user, document_id=document_id)
    if document is None:
        return None
    versions_qs = DocumentVersion.objects.filter(document=document).order_by("-version_no")
    if version_id is not None:
        return versions_qs.filter(id=version_id).first()
    return versions_qs.first()
