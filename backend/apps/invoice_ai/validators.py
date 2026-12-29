"""Strict Pydantic extraction schemas and deterministic Indian GSTIN/math validators."""
import re
from decimal import Decimal, InvalidOperation

from pydantic import BaseModel, Field

_GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
MIN_CONFIDENCE_THRESHOLD = 0.85


class InvoiceLineItemSchema(BaseModel):
    description: str = ""
    hsn_sac: str = ""
    taxable_value: str = "0.00"
    tax_amount: str = "0.00"


class ExtractedInvoiceSchema(BaseModel):
    vendor_name: str = ""
    vendor_gstin: str = ""
    invoice_no: str = ""
    invoice_date: str | None = None
    taxable_value: str = "0.00"
    cgst: str = "0.00"
    sgst: str = "0.00"
    igst: str = "0.00"
    grand_total: str = "0.00"
    line_items: list[InvoiceLineItemSchema] = Field(default_factory=list)
    confidence_scores: dict[str, float] = Field(default_factory=dict)


def parse_decimal_strict(value: str | Decimal | int | float) -> Decimal:
    try:
        return Decimal(str(value).replace(",", "").strip()).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return Decimal("0.00")


def validate_extracted_invoice(
    *,
    vendor_gstin: str,
    taxable_value: Decimal,
    cgst: Decimal,
    sgst: Decimal,
    igst: Decimal,
    grand_total: Decimal,
    confidence_scores: dict[str, float] | None = None,
    check_confidence: bool = True,
) -> list[str]:
    """
    Deterministic Python validation:
      1. 15-character Indian GSTIN format check.
      2. Exact Decimal arithmetic check: taxable_value + cgst + sgst + igst == grand_total.
      3. Optional confidence threshold check (< 0.85 flags review).
    """
    errors: list[str] = []
    cleaned_gstin = (vendor_gstin or "").strip().upper()
    if not _GSTIN_RE.match(cleaned_gstin):
        errors.append(
            f"Invalid 15-character vendor GSTIN format: '{cleaned_gstin or 'EMPTY'}'."
        )

    expected_total = (taxable_value + cgst + sgst + igst).quantize(Decimal("0.01"))
    actual_total = grand_total.quantize(Decimal("0.01"))
    if expected_total != actual_total:
        errors.append(
            f"Arithmetic mismatch: taxable_value + cgst + sgst + igst ({expected_total}) "
            f"!= grand_total ({actual_total})."
        )

    if check_confidence and confidence_scores:
        low_fields = [
            f"{k}={v:.2f}"
            for k, v in confidence_scores.items()
            if float(v) < MIN_CONFIDENCE_THRESHOLD
        ]
        if low_fields:
            errors.append(f"Low OCR/LLM confidence on fields: {', '.join(low_fields)}.")

    return errors
