"""Test settings for CA PracticeOS."""
import os

from .base import *  # noqa: F401, F403

DEBUG = False
JWT_COOKIE_SECURE = False

# Use PostgreSQL when POSTGRES_HOST is explicitly provided for CI/Docker tests;
# otherwise use fast isolated SQLite in-memory DB for local unit tests.
if not os.getenv("USE_POSTGRES_FOR_TESTS", "").strip().lower() in {"1", "true", "yes"}:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": ":memory:",
        }
    }

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "ca-practice-os-test-cache",
    }
}

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
