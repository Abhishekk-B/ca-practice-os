<!-- gst-recon-engine SKILL.md -->
---
name: gst-recon-engine
description: Implements or updates the deterministic GST reconciliation matching engine, Excel/JSON parsers, and discrepancy report generator. Use when working on gst_recon. Don't use for LLM/RAG features or invoice OCR.
---
# GST Reconciliation Engine Builder

1. **Deterministic Only:** Never use LLMs for matching or tax arithmetic. Use Python (`Decimal`, Pandas/Polars, or PostgreSQL set queries).
2. **Staging & Normalization:**
   - Parse client Purchase Register (Excel/CSV) and portal export (JSON/Excel) into a normalized schema.
   - Normalize invoice numbers by stripping spaces, hyphens, leading zeros, and configurable FY prefixes.
3. **Multi-Pass Waterfall:**
   - Pass 1: Exact match (GSTIN + Invoice No + Date + Tax Values).
   - Pass 2: Normalized Invoice No + GSTIN + Value within configurable rupee tolerance (`tolerance_amount` from settings).
   - Pass 3: Value/Date mismatch on same GSTIN + Invoice No.
   - Pass 4: Categorize remaining rows as `MISSING_IN_PORTAL` or `MISSING_IN_BOOKS`.
4. **Async Execution:** Run inside a Celery task on queue `ai_heavy`, updating `GSTReconRun.status` (`PENDING` → `PROCESSING` → `COMPLETED`/`FAILED`).
5. **Testing:** Include pytest fixtures with synthetic matched, rounded, mismatched, and missing rows.