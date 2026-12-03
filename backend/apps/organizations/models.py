"""Organization model representing a tenant workspace."""
from django.db import models

from common.models import BaseModel


class Organization(BaseModel):
    """Tenant organization isolating all business, analytics, and ML data."""

    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=160, unique=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    address = models.TextField(blank=True)
    currency = models.CharField(max_length=10, default="USD")
    timezone = models.CharField(max_length=50, default="UTC")
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta(BaseModel.Meta):
        db_table = "organizations"
        indexes = [
            models.Index(fields=["is_active", "name"]),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.slug})"
