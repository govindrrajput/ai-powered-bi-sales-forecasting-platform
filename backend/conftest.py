"""Shared pytest fixtures for backend test isolation."""
import pytest
from django.core.cache import cache


@pytest.fixture(autouse=True)
def clear_django_cache() -> None:
    """Clear Django cache between tests so rate-limit counters stay isolated per test."""
    cache.clear()
