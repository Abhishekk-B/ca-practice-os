<!-- security-idor-audit SKILL.md -->
---
name: security-idor-audit
description: Audits Django ViewSets, selectors, RAG queries, and file download endpoints for IDOR vulnerabilities, cross-client data leaks, and missing audit logs. Use before merging any PR or completing a milestone. Don't use for UI styling or initial scaffolding.
---
# Security & IDOR Audit

Inspect all modified files in `backend/apps/` and verify:
1. **Queryset Isolation:** Every ViewSet overrides `get_queryset()` to scope data by `request.user` role and assigned/linked `client_org`.
2. **Write Protection:** Every `create`/`update`/`transition` service verifies the actor has permission on the target `client_org`.
3. **File Downloads:** Pre-signed S3 URLs expire in <= 5 minutes, use `Content-Disposition: attachment`, and check `scan_status == 'SAFE'`.
4. **Audit Trail:** Sensitive reads/writes emit an `AuditLog` entry.
5. **Report:** Output a checklist of Pass/Fail items with exact file paths and line numbers for any vulnerability found.