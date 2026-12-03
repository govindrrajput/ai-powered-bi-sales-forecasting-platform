"""Notification model for user-scoped operational and BI alerts."""
from django.conf import settings
from django.db import models

from common.models import OrganizationScopedModel


class NotificationType(models.TextChoices):
    """Notification categories."""

    LOW_STOCK = "LOW_STOCK", "Low Stock Alert"
    ORDER_UPDATE = "ORDER_UPDATE", "Order Update"
    SALES_SUMMARY = "SALES_SUMMARY", "Scheduled Sales Summary"
    FORECAST_READY = "FORECAST_READY", "Forecast Completed"


class Notification(OrganizationScopedModel):
    """In-app and email-backed notification addressed to a specific user."""

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    notification_type = models.CharField(
        max_length=24,
        choices=NotificationType.choices,
        db_index=True,
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    is_read = models.BooleanField(default=False, db_index=True)
    email_sent = models.BooleanField(default=False)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta(OrganizationScopedModel.Meta):
        db_table = "notifications"
        indexes = [
            models.Index(fields=["recipient", "is_read", "created_at"]),
            models.Index(fields=["organization", "notification_type", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"[{self.notification_type}] {self.title} -> {self.recipient.email}"
