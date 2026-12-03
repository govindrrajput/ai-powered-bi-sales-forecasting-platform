"""Audit log model for immutable tracking of critical actions."""
from django.conf import settings
from django.db import models

from common.models import BaseModel


class AuditLog(BaseModel):
    """Append-only record of security and operational events."""

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=100, db_index=True)
    resource_type = models.CharField(max_length=100, db_index=True)
    resource_id = models.CharField(max_length=64, blank=True)
    changes = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta(BaseModel.Meta):
        db_table = "audit_logs"
        indexes = [
            models.Index(fields=["organization", "resource_type", "created_at"]),
            models.Index(fields=["organization", "action", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"[{self.action}] {self.resource_type}:{self.resource_id}"
