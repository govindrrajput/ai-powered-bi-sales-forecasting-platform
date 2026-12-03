"""Test suite settings."""
import os

from .base import *  # noqa: F401, F403

DEBUG = False
SECRET_KEY = "test-only-ephemeral-secret-key-minimum-32-bytes"

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# Use PostgreSQL when TEST_USE_POSTGRES=True; otherwise fall back to isolated SQLite for offline/sandbox test runs.
if os.environ.get("TEST_USE_POSTGRES", "false").lower() != "true":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": ":memory:",
        }
    }
