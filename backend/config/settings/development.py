"""Development settings."""
from .base import *  # noqa: F401, F403

DEBUG = True

if not SECRET_KEY:  # noqa: F405
    SECRET_KEY = "django-insecure-dev-only-key-change-before-production"

ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["localhost", "127.0.0.1", "0.0.0.0"])  # noqa: F405

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
