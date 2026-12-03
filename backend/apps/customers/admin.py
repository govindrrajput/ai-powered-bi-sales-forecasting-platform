"""Admin registration for Customer."""
from django.contrib import admin

from apps.customers.models import Customer


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "segment", "organization", "is_active")
    list_filter = ("segment", "is_active", "organization")
    search_fields = ("name", "email", "company_name")
