"""Admin registration for Inventory and StockMovement."""
from django.contrib import admin

from apps.inventory.models import Inventory, StockMovement


@admin.register(Inventory)
class InventoryAdmin(admin.ModelAdmin):
    list_display = ("product", "quantity_on_hand", "low_stock_threshold", "organization", "updated_at")
    list_filter = ("organization",)
    search_fields = ("product__sku", "product__name")


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ("product", "movement_type", "quantity_delta", "balance_after", "organization", "created_at")
    list_filter = ("movement_type", "organization")
    search_fields = ("product__sku", "reason")
