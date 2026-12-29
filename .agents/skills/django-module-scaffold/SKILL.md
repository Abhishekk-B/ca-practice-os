<!-- django-module-scaffold SKILL.md -->
---
name: django-module-scaffold
description: Scaffolds a new Django app for CA PracticeOS following the Modular Monolith pattern (models, services, selectors, serializers, views, permissions, tests). Use when creating a new backend module. Don't use for editing a single existing file or frontend work.
---
# Django Module Scaffold

When asked to create a new Django module (e.g., `clients`, `tasks`, `billing`):

1. Create the app under `backend/apps/<app_name>/` and register it in `INSTALLED_APPS`.
2. Generate these files with clean separation of concerns:
   - `models.py`: Inherit from `core.models.BaseModel` (UUID PK, timestamps, soft delete). Include `client_org` ForeignKey where applicable.
   - `services.py`: All write operations and multi-step business logic wrapped in `@transaction.atomic`.
   - `selectors.py`: Read queries with `select_related` / `prefetch_related` and role-based queryset filtering.
   - `serializers.py`: Input/output DRF serializers (no business logic).
   - `permissions.py`: Custom DRF permission classes checking RBAC role + client assignment.
   - `views.py`: Thin DRF ViewSets calling `selectors.py` and `services.py`.
   - `urls.py`: Register routes under `/api/v1/`.
   - `tests/test_services.py` and `tests/test_api_permissions.py`.
3. Run `python manage.py makemigrations <app_name>` and verify tests pass with `pytest`.