"""Deterministic CSV, Excel, and JSON parsers for Purchase Register & Portal exports."""
import csv
import io
import json
import re
from decimal import Decimal, InvalidOperation
from typing import Any

from openpyxl import load_workbook

# TODO(CA-VALIDATION): Confirm configurable FY prefix patterns and invoice normalization
# rules (e.g., credit notes vs tax invoices) with a practicing CA.
DEFAULT_FY_PREFIX_RE = re.compile(r"^(?:FY)?\d{2,4}[-/]\d{2,4}[/-]?", re.IGNORECASE)
_CLEAN_INV_RE = re.compile(r"[\s\-_/]+")


def to_decimal(value: Any) -> Decimal:
    """Safely parse monetary values into 2-decimal-place Decimal without floats."""
    if value is None or value == "":
        return Decimal("0.00")
    cleaned = str(value).replace(",", "").strip()
    try:
        return Decimal(cleaned).quantize(Decimal("0.01"))
    except InvalidOperation:
        return Decimal("0.00")


def normalize_invoice_no(raw: str) -> str:
    """Strip configurable FY prefixes, separators, and leading zeros."""
    val = str(raw or "").strip().upper()
    val = DEFAULT_FY_PREFIX_RE.sub("", val)
    val = _CLEAN_INV_RE.sub("", val)
    val = val.lstrip("0")
    return val or "0"


def normalize_staging_row(raw: dict[str, Any]) -> dict[str, Any]:
    """Normalize arbitrary column aliases into a consistent Decimal-string staging dict."""
    lowered = {str(k).strip().lower(): v for k, v in raw.items()}

    def _pick(*keys: str, default: Any = "") -> Any:
        for k in keys:
            if k in lowered and lowered[k] not in (None, ""):
                return lowered[k]
        return default

    gstin = str(_pick("supplier_gstin", "gstin", "vendor_gstin", "ctin", default="")).strip().upper()
    inv_no = str(_pick("invoice_no", "inv_no", "inum", "bill_no", default="")).strip().upper()
    inv_date = str(_pick("invoice_date", "date", "idt", default="")).strip()
    supplier_name = str(_pick("supplier_name", "vendor_name", "party_name", "trdnm", default="")).strip()

    taxable = to_decimal(_pick("taxable_value", "taxable", "txval", default="0"))
    cgst = to_decimal(_pick("cgst", "camt", default="0"))
    sgst = to_decimal(_pick("sgst", "samt", default="0"))
    igst = to_decimal(_pick("igst", "iamt", default="0"))
    total_tax = (cgst + sgst + igst).quantize(Decimal("0.01"))

    raw_grand = _pick("grand_total", "invoice_value", "val", "total", default=None)
    grand_total = (
        to_decimal(raw_grand)
        if raw_grand is not None
        else (taxable + total_tax).quantize(Decimal("0.01"))
    )

    return {
        "supplier_gstin": gstin,
        "supplier_name": supplier_name,
        "invoice_no": inv_no,
        "normalized_invoice_no": normalize_invoice_no(inv_no),
        "invoice_date": inv_date,
        "taxable_value": f"{taxable:.2f}",
        "cgst": f"{cgst:.2f}",
        "sgst": f"{sgst:.2f}",
        "igst": f"{igst:.2f}",
        "total_tax": f"{total_tax:.2f}",
        "grand_total": f"{grand_total:.2f}",
    }


def parse_csv_register(file_bytes: bytes) -> list[dict[str, Any]]:
    text = file_bytes.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    return [normalize_staging_row(row) for row in reader if any(v for v in row.values())]


def parse_excel_register(file_bytes: bytes) -> list[dict[str, Any]]:
    wb = load_workbook(io.BytesIO(file_bytes), read_only=True, data_only=True)
    ws = wb.active
    rows_iter = ws.iter_rows(values_only=True)
    headers = [str(h or "").strip() for h in next(rows_iter, ())]
    if not headers:
        return []
    result: list[dict[str, Any]] = []
    for values in rows_iter:
        if not any(v is not None and str(v).strip() != "" for v in values):
            continue
        raw_dict = dict(zip(headers, values))
        result.append(normalize_staging_row(raw_dict))
    wb.close()
    return result


def parse_portal_json(file_bytes: bytes) -> list[dict[str, Any]]:
    data = json.loads(file_bytes.decode("utf-8"))
    if isinstance(data, list):
        return [normalize_staging_row(item) for item in data]

    # Support standard GSTR-2B JSON structure: data.docdata.b2b or b2b
    b2b = (
        data.get("data", {}).get("docdata", {}).get("b2b")
        or data.get("b2b")
        or data.get("rows")
        or []
    )
    rows: list[dict[str, Any]] = []
    for item in b2b:
        if "inv" in item and isinstance(item["inv"], list):
            ctin = item.get("ctin", "")
            trdnm = item.get("trdnm", "")
            for inv in item["inv"]:
                merged = {**inv, "ctin": ctin, "trdnm": trdnm}
                rows.append(normalize_staging_row(merged))
        else:
            rows.append(normalize_staging_row(item))
    return rows


def parse_register_input(
    *,
    file_bytes: bytes | None = None,
    filename: str = "",
    raw_rows: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Parse uploaded CSV/XLSX/JSON file or normalize inline JSON rows."""
    if raw_rows is not None:
        return [normalize_staging_row(row) for row in raw_rows]
    if file_bytes is None:
        return []

    lower_name = filename.lower()
    if lower_name.endswith((".xlsx", ".xlsm")):
        return parse_excel_register(file_bytes)
    if lower_name.endswith(".json"):
        return parse_portal_json(file_bytes)
    return parse_csv_register(file_bytes)
