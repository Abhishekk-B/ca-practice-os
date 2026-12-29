<!-- ca-domain-security.md -->
---
trigger: model_decision
description: "Apply when implementing authentication, RBAC permissions, document uploads, billing, compliance calendars, or AI/RAG features."
---
# Security & Indian CA Domain Guardrails

1. **RBAC Hierarchy:** Enforce role boundaries: `MANAGING_PARTNER`, `PARTNER`, `MANAGER`, `ARTICLE_ASSISTANT`, `BILLING_ADMIN`, `CLIENT_ADMIN`, `CLIENT_ACCOUNTANT`.
2. **Audit Logging:** Log every sensitive action (document download, soft delete, task approval, compliance date override, AI query) to the append-only `AuditLog` table with `actor_id`, `ip_address`, and `diff_json`.
3. **File Security:** Validate file magic bytes (not just extensions), upload to a quarantine prefix, and require ClamAV scan completion (`scan_status == 'SAFE'`) before allowing downloads or RAG indexing.
4. **AI Isolation:** In RAG queries (`pgvector` + `tsvector`), ALWAYS enforce `WHERE client_org_id = %s` at the SQL level before similarity ranking. Never rely on LLM prompts for tenant isolation.
5. **CA Validation Markers:** Whenever a feature touches statutory deadlines, GST tolerance thresholds, or ICAI public-site guidelines, add a `# TODO(CA-VALIDATION): ...` comment and expose the setting as configurable in the database.