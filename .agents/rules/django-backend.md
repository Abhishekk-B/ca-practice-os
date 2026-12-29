<!-- django-backend.md -->
---
trigger: glob
globs: "backend/**/*.py"
description: "Django, DRF, PostgreSQL, and Celery coding standards for CA PracticeOS."
---
# Django & DRF Backend Standards

1. **App Structure:** Each Django app must contain `models.py`, `serializers.py`, `services.py`, `selectors.py` (complex read queries), `views.py`, `permissions.py`, `tasks.py`, and `tests/`.
2. **API Design:**
   - Prefix all endpoints with `/api/v1/`.
   - Use explicit action endpoints for state transitions (e.g., `POST /tasks/{uuid}/transition/`, `PATCH /invoices/extracted/{uuid}/verify/`) instead of raw `PATCH` on `status`.
   - Return `202 Accepted` with a job/run UUID for async Celery operations.
3. **Database Performance:**
   - Prevent N+1 queries using `select_related()` and `prefetch_related()` in `selectors.py`.
   - Add composite database indexes on `(client_org, created_at)` and `(client_org, status)` for high-volume tables.
4. **Celery Tasks:**
   - Pass only primitive IDs (UUID strings) to Celery tasks—never Django model instances.
   - Make all tasks idempotent and configure explicit `max_retries` and exponential backoff.
   - Route tasks explicitly: `queue="notifications"` or `queue="ai_heavy"`.
5. **Testing:** Write `pytest` unit tests for `services.py` and API permission tests verifying that Client A cannot access Client B's records (expect `404` or `403`).