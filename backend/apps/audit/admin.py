"""Admin registration for AuditLog."""
from django.contrib import admin

from apps.audit.models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("action", "resource_type", "resource_id", "actor", "organization", "created_at")
    list_filter = ("action", "resource_type", "organization")
    search_fields = ("resource_id", "actor__email")
    readonly_fields = ("organization", "actor", "action", "resource_type", "resource_id", "changes", "ip_address", "created_at")
