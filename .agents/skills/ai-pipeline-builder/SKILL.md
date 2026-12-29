<!-- ai-pipeline-builder SKILL.md -->
---
name: ai-pipeline-builder
description: Builds OCR invoice extraction pipelines, Pydantic validators, model-agnostic AI gateway adapters, and client-scoped pgvector hybrid RAG retrieval. Use when working on invoice_ai or rag_assistant. Don't use for deterministic GST math or standard CRUD.
---
# AI Pipeline Builder

1. **Model-Agnostic Gateway:** Route all LLM and OCR calls through `backend/apps/ai_gateway/` adapters. Never hardcode vendor SDK calls directly inside views or tasks.
2. **Invoice Extraction (`invoice_ai`):**
   - Extract text/tables via OCR adapter → parse into strict Pydantic schema via LLM adapter.
   - Run deterministic Python validation: GSTIN 15-char format check and arithmetic check (`taxable_value + cgst + sgst + igst == grand_total`).
   - Flag any failed check or low confidence score as `NEEDS_REVIEW` for the HITL UI.
3. **Hybrid RAG (`rag_assistant`):**
   - Chunk documents preserving `page_number` and Markdown tables.
   - Combine `pgvector` cosine similarity with PostgreSQL `tsvector` full-text search.
   - Enforce `WHERE client_org_id = %s` in SQL before ranking.
   - Return structured JSON: `{"answer": "...", "citations": [{"document_id": "...", "document_name": "...", "page_number": 1}]}`.
4. **Telemetry:** Log token usage, latency, and estimated cost per `client_org` in PostgreSQL.