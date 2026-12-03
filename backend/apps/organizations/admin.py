"""Admin registration for organizations."""
from django.contrib import admin

from apps.organizations.models import Organization


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "currency", "is_active", "created_at")
    search_fields = ("name", "slug", "email")
    list_filter = ("is_active", "currency")
