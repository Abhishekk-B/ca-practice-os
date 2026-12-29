<!-- ARCHITECTURE.md -->
# CA PracticeOS — System Architecture Specification

> **Purpose:** Single source of truth for system design, data modeling, API contracts, security boundaries, and AI pipelines. Reference this document before scaffolding modules, writing migrations, or designing endpoints.

---

## 1. System Overview & Interfaces

CA PracticeOS is a multi-role B2B practice management platform for Indian Chartered Accountancy firms.

| Interface | Target Users | Primary Scope |
| :--- | :--- | :--- |
| **1. Public Portfolio Website** | Unauthenticated visitors / prospects | Firm profile, practice areas, resources, rate-limited inquiry form (creates CRM Prospect). |
| **2. CA / Admin Dashboard** | Partners, Managers, Articles, Billing Admin | Client CRM, Services/Onboarding, Document Vault, Compliance Calendar, Maker-Checker Tasks, GST Recon, Invoice OCR HITL, AI Assistant, Billing. |
| **3. Client Portal** | Client Primary Admin, Client Accountant | Self-service dashboard, document uploads/downloads, external task status, fee invoices/payments, optional scoped AI Assistant. |

---

## 2. Tech Stack & Infrastructure Topology

- **Frontend:** React, TypeScript (strict), Tailwind CSS, TanStack Query (server state & async job polling), Zustand (client UI state).
- **Backend:** Django + Django REST Framework (DRF), Gunicorn/Uvicorn.
- **Database:** PostgreSQL 16 with `pgvector` extension (transactional data + vector embeddings + `tsvector` full-text search).
- **Async & Caching:** Celery + Redis (DB `0` for cache/throttling, DB `1` for Celery broker).
- **Storage:** S3-compatible Object Storage in an Indian region (e.g., `ap-south-1`), versioning enabled.
- **Deployment:** Docker Compose (local/staging) → containerized cloud deployment behind Nginx/ALB with TLS 1.3.

### Celery Queue Topology
| Queue Name | Worker Profile | Tasks |
| :--- | :--- | :--- |
| `default` | Lightweight | Compliance event generation, audit/report exports, ClamAV virus scans. |
| `notifications` | Low-latency | Email, WhatsApp Business API, In-App notifications, OTPs. |
| `ai_heavy` | High-memory / CPU | OCR extraction, LLM structured parsing, RAG chunking/embedding, GST reconciliation. |

---

## 3. Backend Architecture: Modular Monolith

All backend code lives under `backend/apps/`. Follow strict separation of concerns:
- `models.py`: Schema, constraints, indexes, simple properties.
- `selectors.py`: Read-only queries (`select_related`/`prefetch_related`, role-scoped filtering).
- `services.py`: All write operations and business logic wrapped in `@transaction.atomic`.
- `serializers.py`: Input validation and JSON formatting only (no business logic).
- `views.py`: Thin DRF ViewSets (HTTP, permissions, delegating to selectors/services).
- `tasks.py`: Idempotent Celery tasks accepting UUID strings only (never model instances).

### Django App Directory
| App | Responsibility |
| :--- | :--- |
| `core` | `BaseModel` (UUID PK, timestamps, soft-delete manager), custom exception handler, pagination. |
| `accounts` | Custom `User`, JWT + HttpOnly refresh cookies, TOTP MFA, RBAC roles. |
| `public_site` | Firm profile CMS endpoints, throttled/CAPTCHA-protected lead capture. |
| `clients` | `ClientGroup`, `ClientOrganization`, `ClientContact`, statutory IDs, `StaffClientAssignment`. |
| `services` | Service catalog, `ClientServiceSubscription`, onboarding checklists. |
| `compliance` | Rule-driven `ComplianceTemplate`, `ComplianceEvent`, Partner deadline overrides. |
| `tasks` | Maker-checker tasks, state-machine transitions, internal/external comments, time logs. |
| `documents` | Folder taxonomy (`Client -> FY -> Category -> Document`), `DocumentVersion`, 2-step S3 pre-signed URLs, ClamAV scan status. |
| `gst_recon` | Deterministic Purchase Register vs. Portal matching engine, discrepancy reports. |
| `invoice_ai` | OCR + LLM Pydantic extraction pipeline, arithmetic validation, HITL verification state. |
| `rag_assistant` | Document chunking, `pgvector` + `tsvector` hybrid search, cited Q&A. |
| `ai_gateway` | Model-agnostic adapter layer for LLM/OCR providers, retries, token/cost telemetry. |
| `billing` | Retainer/milestone `FeeInvoice`, `PaymentRecord`, TDS tracking, idempotent payment webhooks. |
| `notifications` | Multi-channel template dispatcher (Email, WhatsApp, In-App) + delivery logs. |
| `audit` | Append-only `AuditLog` tracking sensitive reads, writes, downloads, and AI queries. |

---

## 4. Core Data Model & Schema Conventions

### Mandatory Conventions
1. **Primary Keys:** `UUIDField` (`UUIDv4` or `UUIDv7`) on all external-facing models.
2. **Soft Deletes:** Inherit from `core.models.BaseModel` (`is_deleted`, `deleted_at`). Never hard-delete financial, tax, or document records.
3. **Money:** Always `DecimalField(max_digits=14, decimal_places=2)`. Never `FloatField`.
4. **Semi-Structured Data:** Use `JSONB` for OCR confidence scores, extracted line items, reconciliation diffs, and audit diffs.
5. **Indexing:** Add composite indexes on `(client_org, created_at)` and `(client_org, status)` on all high-volume tables.

### Entity Relationships
- `ClientGroup` (1:N) → `ClientOrganization` (`entity_type`, `pan`, `gstin`, `tan`, `cin`, `status`)
- `ClientOrganization` (1:N) → `ClientContact` (linked to `User`), `StaffClientAssignment` (linked to `User`)
- `ClientOrganization` (1:N) → `ClientServiceSubscription` (linked to `Service`)
- `ComplianceTemplate` (1:N) → `ComplianceEvent` (`due_date`, `override_date`, `fy`) (1:N) → `Task` (`assignee`, `reviewer`, `approver`, `status`, `due_date`)
- `ClientOrganization` (1:N) → `Document` (`fy`, `category`, `status`) (1:N) → `DocumentVersion` (`s3_key`, `sha256_hash`, `version_no`, `scan_status`)
- `DocumentVersion` (1:N) → `DocumentChunk` (`content`, `page_number`, `embedding` [vector], `search_vector` [tsvector])
- `DocumentVersion` (1:1 / 1:N) → `ExtractedInvoice` (`vendor_gstin`, `invoice_no`, `taxable_value`, `cgst`, `sgst`, `igst`, `grand_total`, `confidence_json`, `is_verified`)
- `ClientOrganization` (1:N) → `GSTReconRun` (`period`, `status`, `summary_json`) (1:N) → `GSTReconItem` (`match_status`, `diff_json`)
- `ClientOrganization` (1:N) → `FeeInvoice` (`invoice_no`, `subtotal`, `tax`, `status`) (1:N) → `PaymentRecord` (`amount`, `tds_deducted`, `mode`, `paid_at`)
- **Cross-Cutting:** `NotificationLog`, `AuditLog` (append-only, no DB-level `UPDATE`/`DELETE`).

---

## 5. Roles, Permissions & Tenant Isolation

### Roles
- **CA Staff:** `MANAGING_PARTNER`, `PARTNER`, `MANAGER`, `ARTICLE_ASSISTANT`, `BILLING_ADMIN`.
- **Client Users:** `CLIENT_ADMIN` (Director/Proprietor), `CLIENT_ACCOUNTANT`.
- **Public:** Unauthenticated visitor.

### Enforcement Rules
- **Queryset Scoping:** Every DRF ViewSet must override `get_queryset()` to filter by `client_org` based on `request.user`:
  - `CLIENT_*` → only `user.linked_client_orgs`.
  - `ARTICLE_ASSISTANT` / `MANAGER` → only `user.assigned_client_orgs`.
  - `PARTNER` / `MANAGING_PARTNER` → assigned or all clients per firm policy.
- **Zero Trust on Payloads:** Never trust a raw `client_org_id` in request bodies without verifying actor permissions in `services.py`. Return `404` on unauthorized UUID access to prevent IDOR enumeration.
- **Task Maker-Checker:** `ARTICLE_ASSISTANT` prepares → `MANAGER` reviews → `PARTNER` approves. Clients only see mapped external statuses (`Documents Pending`, `In Progress`, `Completed`).

---

## 6. API Contract & Conventions

- **Base Path:** `/api/v1/`
- **Error Envelope:** `{"code": "ERROR_CODE", "message": "Human readable", "field_errors": {}}`
- **State Transitions:** Use explicit action endpoints instead of raw `PATCH` on `status`:
  - `POST /api/v1/tasks/{uuid}/transition/`
  - `POST /api/v1/compliance/events/{uuid}/override-date/`
  - `PATCH /api/v1/invoices/extracted/{uuid}/verify/`
- **2-Step Direct Uploads:**
  1. `POST /api/v1/clients/{uuid}/documents/upload-url/` → returns S3 pre-signed `PUT` URL (quarantine prefix).
  2. `POST /api/v1/documents/{uuid}/confirm-upload/` → triggers ClamAV scan + async indexing.
- **Async Jobs (`202 Accepted`):**
  - `POST /api/v1/clients/{uuid}/gst-recon/runs/` → returns `run_id`; poll `GET /api/v1/gst-recon/runs/{uuid}/`.
  - `POST /api/v1/clients/{uuid}/invoices/extract/` → returns job ID; poll until `NEEDS_REVIEW` or `READY`.
- **AI Assistant:** `POST /api/v1/clients/{uuid}/assistant/query/` → returns `answer` + structured `citations[]` (`document_id`, `document_name`, `page_number`).

---

## 7. Security & Compliance Guardrails

1. **Auth:** Short-lived JWT Access Token (15m) + Refresh Token in `HttpOnly`, `Secure`, `SameSite=Strict` cookie. Mandatory TOTP MFA for CA staff.
2. **Encryption:** TLS 1.3 in transit; AES-256 (SSE-KMS) at rest; application-level encryption for ultra-sensitive credentials/IDs.
3. **File Safety:** Validate magic bytes; quarantine until ClamAV marks `scan_status == 'SAFE'`; serve downloads via 5-minute pre-signed URLs with `Content-Disposition: attachment`.
4. **AI Privacy:** Zero Data Retention (ZDR) LLM API tiers; mask unnecessary PII before external calls; hard SQL `WHERE client_org_id = %s` before vector search.
5. **No Hardcoded Statutory Rules:** Never hardcode Indian tax deadlines or GST thresholds as constants. Make them DB-configurable and tag with `# TODO(CA-VALIDATION)`.

---

## 8. AI & Automation Pipelines

### A. Invoice Extraction (`invoice_ai`)
1. Pre-process PDF/image → Layout-aware OCR (`ai_gateway`).
2. LLM extracts structured JSON validated against a strict **Pydantic** schema.
3. **Deterministic Python Validator:** Verify 15-char GSTIN format and exact arithmetic (`taxable_value + cgst + sgst + igst == grand_total`).
4. Flag any failed check or low-confidence field as `NEEDS_REVIEW` for the React side-by-side HITL UI.

### B. GST Reconciliation (`gst_recon`)
- **Pure Deterministic Core (No LLM for math):**
  - Ingest Purchase Register (Excel/CSV) + Portal Export (JSON/Excel) into normalized staging tables.
  - **Pass 1:** Exact match (GSTIN + Invoice No + Date + Tax Values).
  - **Pass 2:** Normalized Invoice No (strip spaces/hyphens/leading zeros/FY prefixes) + GSTIN + Value within configurable rupee tolerance.
  - **Pass 3:** Value/Date mismatch on same GSTIN + Invoice No.
  - **Pass 4:** Remaining rows marked `MISSING_IN_PORTAL` or `MISSING_IN_BOOKS`.
- **Optional AI Layer:** Plain-English executive summary and vendor follow-up email drafts.

### C. AI Document Assistant (`rag_assistant`)
- **Indexing:** Preserve page numbers and Markdown tables → chunk (500–800 tokens with overlap) → store in `DocumentChunk` with `client_org_id`, `document_id`, `fy`, `page_number`.
- **Retrieval:** Hybrid search (`pgvector` cosine similarity + PostgreSQL `tsvector` keyword search) strictly filtered by `WHERE client_org_id = %s`.
- **Generation:** Grounded prompt requiring inline citations `[Doc Name, p. X]` and explicit refusal when context is missing.

---

## 9. Development Milestones

- **Phase 0 (Weeks 1–2):** Monorepo, Docker Compose (`db`, `redis`, `backend`, `celery_default`, `celery_ai`, `celery_beat`, `frontend`), `core`, `accounts` (JWT + MFA + RBAC).
- **Phase 1 (Weeks 3–6):** `public_site`, `clients` CRM, `documents` Vault (S3 pre-signed + ClamAV), `audit` logging.
- **Phase 2 (Weeks 7–10):** `services`, `compliance` calendar (rule-driven + Celery Beat), `tasks` (maker-checker), `notifications`.
- **Phase 3 (Weeks 11–14):** Client Portal UI, `billing` (invoices, payments, TDS, webhooks).
- **Phase 4 (Weeks 15–20):** `gst_recon`, `invoice_ai` (+ HITL UI), `rag_assistant` (+ `ai_gateway` telemetry).
- **Phase 5 (Weeks 21–24):** Security/IDOR pentest, Celery load testing, pilot launch with 1 practicing CA firm.

---

## 10. Items Requiring Practicing CA Validation

1. **ICAI Website Guidelines:** Permitted copy, disclaimers, and lead-capture wording for `public_site`.
2. **Compliance Templates:** Exact statutory compliances, entity applicability, and internal reminder lead times.
3. **GST Recon Rules:** Rupee rounding tolerances, credit/debit note handling, RCM rules, and export formats (Tally/Zoho).
4. **Document Taxonomy & Retention:** Standard FY folder structure and mandatory retention periods.
5. **Billing Rules:** Firm invoice numbering, GST/SAC codes on CA fees, reimbursements, and TDS receivable tracking.
6. **AI & Confidentiality Policy:** Client consent language for cloud AI processing and Client Portal AI access policy.