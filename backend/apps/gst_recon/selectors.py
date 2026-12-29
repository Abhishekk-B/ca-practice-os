"""Role-scoped selectors for GST reconciliation runs."""
from uuid import UUID

from django.db.models import QuerySet

from apps.accounts.models import User
from apps.clients.selectors import get_accessible_client_orgs

from .models import GSTReconRun


def get_accessible_recon_runs(*, user: User) -> QuerySet[GSTReconRun]:
    """Return GSTReconRuns scoped strictly to accessible ClientOrganizations."""
    if not user or not user.is_authenticated or not user.is_ca_staff:
        return GSTReconRun.objects.none()
    accessible_orgs = get_accessible_client_orgs(user=user)
    return (
        GSTReconRun.objects.select_related("client_org", "initiated_by")
        .prefetch_related("items")
        .filter(client_org__in=accessible_orgs)
    )


def get_recon_run_for_actor(*, user: User, run_id: str | UUID) -> GSTReconRun | None:
    """Return a GSTReconRun only if actor can access its client_org."""
    return get_accessible_recon_runs(user=user).filter(id=run_id).first()
