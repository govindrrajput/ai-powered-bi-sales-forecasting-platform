"""Serializers for Category and Product."""
from rest_framework import serializers

from apps.catalog.models import Category, Product


class CategorySerializer(serializers.ModelSerializer):
    """Serializer for product categories."""

    slug = serializers.SlugField(required=False, allow_blank=True)
    parent_name = serializers.CharField(source="parent.name", read_only=True, default=None)

    class Meta:
        model = Category
        fields = [
            "id",
            "organization",
            "parent",
            "parent_name",
            "name",
            "slug",
            "description",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "organization", "created_at", "updated_at"]


class ProductSerializer(serializers.ModelSerializer):
    """Serializer for products including current stock quantity."""

    category_name = serializers.CharField(source="category.name", read_only=True)
    quantity_on_hand = serializers.IntegerField(source="inventory.quantity_on_hand", read_only=True, default=0)
    initial_stock = serializers.IntegerField(write_only=True, required=False, min_value=0, default=0)

    class Meta:
        model = Product
        fields = [
            "id",
            "organization",
            "category",
            "category_name",
            "sku",
            "name",
            "description",
            "cost_price",
            "selling_price",
            "status",
            "reorder_level",
            "unit",
            "quantity_on_hand",
            "initial_stock",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "organization", "quantity_on_hand", "created_at", "updated_at"]


class ProductUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating an existing product."""

    class Meta:
        model = Product
        fields = [
            "category",
            "sku",
            "name",
            "description",
            "cost_price",
            "selling_price",
            "status",
            "reorder_level",
            "unit",
        ]
