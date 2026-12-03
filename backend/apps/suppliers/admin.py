"""Admin registration for Supplier models."""
from django.contrib import admin

from apps.suppliers.models import PurchaseRecord, Supplier, SupplierProduct


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ("name", "contact_person", "email", "lead_time_days", "is_active", "organization")
    list_filter = ("is_active", "organization")
    search_fields = ("name", "email")


@admin.register(SupplierProduct)
class SupplierProductAdmin(admin.ModelAdmin):
    list_display = ("supplier", "product", "unit_cost", "is_preferred")


@admin.register(PurchaseRecord)
class PurchaseRecordAdmin(admin.ModelAdmin):
    list_display = ("reference_no", "supplier", "product", "quantity", "total_cost", "purchased_at")
    list_filter = ("organization", "supplier")
