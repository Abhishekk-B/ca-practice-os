"""Celery task executing deterministic GST reconciliation on the `ai_heavy` queue."""
import logging

from celery import shared_task
from django.db import transaction

from apps.audit.services import log_audit_event

from .engine import run_four_pass_waterfall
from .models import GSTReconItem, GSTReconRun, ReconRunStatus

logger = logging.getLogger(__name__)


@shared_task(queue="ai_heavy", bind=True, max_retries=3)
def run_gst_reconciliation(self, run_id: str) -> str:
    """Execute 4-pass waterfall reconciliation for a GSTReconRun UUID."""
    run = GSTReconRun.objects.select_related("client_org", "initiated_by").filter(id=run_id).first()
    if run is None:
        logger.warning("run_gst_reconciliation skipped; missing run_id=%s", run_id)
        return "MISSING"

    run.status = ReconRunStatus.PROCESSING
    run.save(update_fields=["status", "updated_at"])

    try:
        items_data, summary = run_four_pass_waterfall(
            books_rows=run.books_payload_json or [],
            portal_rows=run.portal_payload_json or [],
            tolerance_amount=run.tolerance_amount,
        )

        with transaction.atomic():
            GSTReconItem.objects.filter(run=run).delete()
            GSTReconItem.objects.bulk_create(
                [
                    GSTReconItem(
                        run=run,
                        match_status=row["match_status"],
                        books_data_json=row["books_data_json"],
                        portal_data_json=row["portal_data_json"],
                        diff_json=row["diff_json"],
                    )
                    for row in items_data
                ]
            )
            run.status = ReconRunStatus.COMPLETED
            run.summary_json = summary
            run.error_message = ""
            run.save(update_fields=["status", "summary_json", "error_message", "updated_at"])

            log_audit_event(
                actor=run.initiated_by,
                action="GST_RECON_COMPLETED",
                target_type="GSTReconRun",
                target_id=run.id,
                client_org_id=run.client_org_id,
                diff_json={"period": run.period, "counts": summary.get("counts", {})},
            )
        return ReconRunStatus.COMPLETED
    except Exception as exc:
        run.status = ReconRunStatus.FAILED
        run.error_message = str(exc)
        run.save(update_fields=["status", "error_message", "updated_at"])
        logger.exception("GST reconciliation failed for run_id=%s", run_id)
        return ReconRunStatus.FAILED
