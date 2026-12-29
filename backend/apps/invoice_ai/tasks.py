"""Celery task running OCR -> LLM Pydantic extraction -> deterministic validator on `ai_heavy`."""
import logging
from datetime import date

from celery import shared_task

from apps.ai_gateway.models import AIFeature
from apps.ai_gateway.services import get_ai_provider, log_ai_usage

from .models import ExtractedInvoice, ExtractionStatus
from .validators import ExtractedInvoiceSchema, parse_decimal_strict, validate_extracted_invoice

logger = logging.getLogger(__name__)


@shared_task(queue="ai_heavy", bind=True, max_retries=3)
def extract_invoice_task(self, extracted_invoice_id: str) -> str:
    """Extract structured invoice fields via ai_gateway and run deterministic validation."""
    extracted = (
        ExtractedInvoice.objects.select_related("client_org", "document_version")
        .filter(id=extracted_invoice_id)
        .first()
    )
    if extracted is None:
        logger.warning("extract_invoice_task skipped; missing id=%s", extracted_invoice_id)
        return "MISSING"

    provider = get_ai_provider()
    version = extracted.document_version

    try:
        # In production S3 mode, bytes would be downloaded from S3; in mock/local mode pass key/filename.
        sample_bytes = b""
        ocr_res = provider.extract_text(
            file_bytes=sample_bytes,
            content_type=version.content_type,
            filename=version.original_filename,
        )
        log_ai_usage(
            client_org=extracted.client_org,
            feature=AIFeature.INVOICE_OCR,
            provider=ocr_res.provider,
            model_name=ocr_res.model_name,
            input_tokens=ocr_res.input_tokens,
            output_tokens=ocr_res.output_tokens,
            latency_ms=ocr_res.latency_ms,
        )

        llm_res = provider.generate_structured(
            system_prompt=(
                "Extract Indian GST tax invoice fields accurately into the provided JSON schema. "
                "Do not guess values."
            ),
            user_prompt=f"Filename: {version.original_filename}\n\nOCR Text:\n{ocr_res.raw_text}",
            response_schema=ExtractedInvoiceSchema,
        )
        log_ai_usage(
            client_org=extracted.client_org,
            feature=AIFeature.INVOICE_OCR,
            provider=llm_res.provider,
            model_name=llm_res.model_name,
            input_tokens=llm_res.input_tokens,
            output_tokens=llm_res.output_tokens,
            latency_ms=llm_res.latency_ms,
        )

        schema: ExtractedInvoiceSchema = llm_res.parsed
        taxable_value = parse_decimal_strict(schema.taxable_value)
        cgst = parse_decimal_strict(schema.cgst)
        sgst = parse_decimal_strict(schema.sgst)
        igst = parse_decimal_strict(schema.igst)
        grand_total = parse_decimal_strict(schema.grand_total)

        parsed_date = None
        if schema.invoice_date:
            try:
                parsed_date = date.fromisoformat(schema.invoice_date)
            except ValueError:
                parsed_date = None

        validation_errors = validate_extracted_invoice(
            vendor_gstin=schema.vendor_gstin,
            taxable_value=taxable_value,
            cgst=cgst,
            sgst=sgst,
            igst=igst,
            grand_total=grand_total,
            confidence_scores=schema.confidence_scores,
            check_confidence=True,
        )

        extracted.vendor_name = schema.vendor_name
        extracted.vendor_gstin = schema.vendor_gstin.strip().upper()
        extracted.invoice_no = schema.invoice_no.strip()
        extracted.invoice_date = parsed_date
        extracted.taxable_value = taxable_value
        extracted.cgst = cgst
        extracted.sgst = sgst
        extracted.igst = igst
        extracted.grand_total = grand_total
        extracted.line_items_json = [item.model_dump() for item in schema.line_items]
        extracted.confidence_json = schema.confidence_scores
        extracted.validation_errors_json = validation_errors
        extracted.status = (
            ExtractionStatus.NEEDS_REVIEW if validation_errors else ExtractionStatus.READY
        )
        extracted.save()
        return extracted.status
    except Exception as exc:
        extracted.status = ExtractionStatus.FAILED
        extracted.validation_errors_json = [f"Extraction pipeline error: {exc}"]
        extracted.save(update_fields=["status", "validation_errors_json", "updated_at"])
        logger.exception("extract_invoice_task failed for id=%s", extracted_invoice_id)
        return ExtractionStatus.FAILED
