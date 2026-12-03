"""Admin registration for Notification."""
from django.contrib import admin

from apps.notifications.models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("title", "notification_type", "recipient", "is_read", "email_sent", "created_at")
    list_filter = ("notification_type", "is_read", "email_sent", "organization")
    search_fields = ("title", "recipient__email")
