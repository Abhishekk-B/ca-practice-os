<!-- AGENTS.md -->
# CA PracticeOS — Workspace Rules

## Project Overview
CA PracticeOS is an AI-powered Chartered Accountant Practice Management Platform for Indian CA firms.
It has three interfaces:
1. Public CA Portfolio Website
2. CA / Admin Practice Management Dashboard
3. Client Portal

Read `docs/ARCHITECTURE.md` before designing new modules or database tables.

## Tech Stack
- Backend: Django, Django REST Framework (DRF), PostgreSQL 16 (+ pgvector), Celery, Redis.
- Frontend: React, TypeScript, Tailwind CSS, TanStack Query, Zustand.
- Storage & Infra: S3-compatible Object Storage (Indian region), Docker Compose.

## Non-Negotiable Architecture Rules
1. **Modular Monolith + Service Layer:** Keep Views/ViewSets thin (HTTP + permissions only) and Serializers strictly for validation/serialization. Put all business logic in `<app>/services.py` wrapped in `transaction.atomic()` where needed.
2. **UUIDs & Soft Deletes:** Use `UUIDField` primary keys on all external-facing models. Inherit from `core.models.BaseModel` (timestamps + soft-delete `is_deleted`/`deleted_at`). Never hard-delete financial, tax, or document records.
3. **Money & Precision:** Always use `DecimalField(max_digits=14, decimal_places=2)` for monetary values. Never use `FloatField`.
4. **Strict Tenant/Client Isolation:** Every client-owned query must filter by `client_org` based on the authenticated user's role and assignments inside `get_queryset()`. Never trust a raw `client_id` from request payloads without permission checks.
5. **Async Heavy Work:** Never run OCR, LLM calls, RAG indexing, virus scanning, or GST reconciliation synchronously inside a Django HTTP request. Dispatch to dedicated Celery queues (`default`, `notifications`, `ai_heavy`).
6. **No Invented Indian Statutory Rules:** Never hardcode Indian tax deadlines, GST due dates, or ICAI compliance rules as immutable constants. Build rule-driven templates (`ComplianceTemplate`) that a practicing CA can configure and override.
7. **Verification:** Run `pytest` (backend) and `npm run typecheck` (frontend) after implementing changes.