"""Admin registration for catalog models."""
from django.contrib import admin

from apps.catalog.models import Category, Product


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "organization", "is_active")
    list_filter = ("is_active", "organization")
    search_fields = ("name", "slug")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("sku", "name", "category", "selling_price", "status", "organization")
    list_filter = ("status", "organization", "category")
    search_fields = ("sku", "name")
