"""Pure deterministic 4-pass GST reconciliation waterfall engine (no LLMs)."""
from decimal import Decimal
from typing import Any

from .models import ReconMatchStatus


def _d(val: Any) -> Decimal:
    return Decimal(str(val or "0.00")).quantize(Decimal("0.01"))


def _compute_diff(books: dict[str, Any], portal: dict[str, Any]) -> dict[str, Any]:
    diff: dict[str, Any] = {}
    for field in ("taxable_value", "cgst", "sgst", "igst", "total_tax", "grand_total"):
        delta = _d(books.get(field)) - _d(portal.get(field))
        if delta != Decimal("0.00"):
            diff[field] = {
                "books": books.get(field, "0.00"),
                "portal": portal.get(field, "0.00"),
                "delta": f"{delta:.2f}",
            }
    if books.get("invoice_date") != portal.get("invoice_date"):
        diff["invoice_date"] = {
            "books": books.get("invoice_date", ""),
            "portal": portal.get("invoice_date", ""),
        }
    if books.get("invoice_no") != portal.get("invoice_no"):
        diff["invoice_no"] = {
            "books": books.get("invoice_no", ""),
            "portal": portal.get("invoice_no", ""),
        }
    return diff


def run_four_pass_waterfall(
    *,
    books_rows: list[dict[str, Any]],
    portal_rows: list[dict[str, Any]],
    tolerance_amount: Decimal,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Execute the 4-pass deterministic matching waterfall:
      Pass 1: Exact match (GSTIN + Invoice No + Date + Tax Values)
      Pass 2: Normalized Invoice No + GSTIN + Value within tolerance_amount
      Pass 3: Value/Date mismatch on same GSTIN + Invoice No (exact or normalized)
      Pass 4: Remaining unmatched -> MISSING_IN_PORTAL / MISSING_IN_BOOKS
    """
    matched_books: set[int] = set()
    matched_portal: set[int] = set()
    results: list[dict[str, Any]] = []

    # Pass 1: Exact match
    for b_idx, b in enumerate(books_rows):
        for p_idx, p in enumerate(portal_rows):
            if p_idx in matched_portal:
                continue
            if (
                b["supplier_gstin"] == p["supplier_gstin"]
                and b["invoice_no"] == p["invoice_no"]
                and b["invoice_date"] == p["invoice_date"]
                and _d(b["taxable_value"]) == _d(p["taxable_value"])
                and _d(b["cgst"]) == _d(p["cgst"])
                and _d(b["sgst"]) == _d(p["sgst"])
                and _d(b["igst"]) == _d(p["igst"])
            ):
                matched_books.add(b_idx)
                matched_portal.add(p_idx)
                results.append(
                    {
                        "match_status": ReconMatchStatus.EXACT_MATCH,
                        "books_data_json": b,
                        "portal_data_json": p,
                        "diff_json": {},
                    }
                )
                break

    # Pass 2: Normalized Invoice No + GSTIN + Tax/Total within tolerance_amount
    for b_idx, b in enumerate(books_rows):
        if b_idx in matched_books:
            continue
        for p_idx, p in enumerate(portal_rows):
            if p_idx in matched_portal:
                continue
            if (
                b["supplier_gstin"] == p["supplier_gstin"]
                and b["normalized_invoice_no"] == p["normalized_invoice_no"]
            ):
                tax_diff = abs(_d(b["total_tax"]) - _d(p["total_tax"]))
                total_diff = abs(_d(b["grand_total"]) - _d(p["grand_total"]))
                if tax_diff <= tolerance_amount and total_diff <= tolerance_amount:
                    matched_books.add(b_idx)
                    matched_portal.add(p_idx)
                    results.append(
                        {
                            "match_status": ReconMatchStatus.TOLERANCE_MATCH,
                            "books_data_json": b,
                            "portal_data_json": p,
                            "diff_json": _compute_diff(b, p),
                        }
                    )
                    break

    # Pass 3: Value or Date mismatch on same GSTIN + (exact or normalized) Invoice No
    for b_idx, b in enumerate(books_rows):
        if b_idx in matched_books:
            continue
        for p_idx, p in enumerate(portal_rows):
            if p_idx in matched_portal:
                continue
            same_gstin = b["supplier_gstin"] == p["supplier_gstin"]
            same_inv = (
                b["invoice_no"] == p["invoice_no"]
                or b["normalized_invoice_no"] == p["normalized_invoice_no"]
            )
            if same_gstin and same_inv:
                matched_books.add(b_idx)
                matched_portal.add(p_idx)
                results.append(
                    {
                        "match_status": ReconMatchStatus.VALUE_DATE_MISMATCH,
                        "books_data_json": b,
                        "portal_data_json": p,
                        "diff_json": _compute_diff(b, p),
                    }
                )
                break

    # Pass 4: Remaining unmatched rows
    for b_idx, b in enumerate(books_rows):
        if b_idx not in matched_books:
            results.append(
                {
                    "match_status": ReconMatchStatus.MISSING_IN_PORTAL,
                    "books_data_json": b,
                    "portal_data_json": {},
                    "diff_json": {"missing_in": "PORTAL"},
                }
            )

    for p_idx, p in enumerate(portal_rows):
        if p_idx not in matched_portal:
            results.append(
                {
                    "match_status": ReconMatchStatus.MISSING_IN_BOOKS,
                    "books_data_json": {},
                    "portal_data_json": p,
                    "diff_json": {"missing_in": "BOOKS"},
                }
            )

    counts = {status_val: 0 for status_val in ReconMatchStatus.values}
    for row in results:
        counts[row["match_status"]] += 1

    books_tax = sum((_d(r["total_tax"]) for r in books_rows), Decimal("0.00"))
    portal_tax = sum((_d(r["total_tax"]) for r in portal_rows), Decimal("0.00"))

    summary = {
        "total_books_rows": len(books_rows),
        "total_portal_rows": len(portal_rows),
        "counts": counts,
        "books_total_tax": f"{books_tax:.2f}",
        "portal_total_tax": f"{portal_tax:.2f}",
        "tax_variance": f"{(books_tax - portal_tax):.2f}",
    }
    return results, summary
