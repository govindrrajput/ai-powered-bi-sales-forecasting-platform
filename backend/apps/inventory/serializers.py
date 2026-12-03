"""Serializers for inventory and stock movements."""
from decimal import Decimal

from rest_framework import serializers

from apps.inventory.models import Inventory, MovementType, StockMovement


class InventorySerializer(serializers.ModelSerializer):
    """Inventory record enriched with product details and valuation."""

    product_sku = serializers.CharField(source="product.sku", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    category_name = serializers.CharField(source="product.category.name", read_only=True)
    cost_price = serializers.DecimalField(source="product.cost_price", max_digits=14, decimal_places=2, read_only=True)
    selling_price = serializers.DecimalField(source="product.selling_price", max_digits=14, decimal_places=2, read_only=True)
    stock_cost_value = serializers.SerializerMethodField()
    is_low_stock = serializers.BooleanField(read_only=True)

    class Meta:
        model = Inventory
        fields = [
            "id",
            "organization",
            "product",
            "product_sku",
            "product_name",
            "category_name",
            "quantity_on_hand",
            "reserved_quantity",
            "low_stock_threshold",
            "is_low_stock",
            "cost_price",
            "selling_price",
            "stock_cost_value",
            "updated_at",
        ]

    def get_stock_cost_value(self, obj: Inventory) -> str:
        val = Decimal(obj.quantity_on_hand) * obj.product.cost_price
        return str(val.quantize(Decimal("0.01")))


class StockAdjustmentSerializer(serializers.Serializer):
    """Payload for manual stock-in, stock-out, or signed stock adjustment."""

    product_id = serializers.UUIDField()
    movement_type = serializers.ChoiceField(choices=MovementType.choices)
    quantity = serializers.IntegerField()
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class StockMovementSerializer(serializers.ModelSerializer):
    """Read-only serializer for stock movement history."""

    product_sku = serializers.CharField(source="product.sku", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    performed_by_email = serializers.EmailField(source="performed_by.email", read_only=True, default=None)

    class Meta:
        model = StockMovement
        fields = [
            "id",
            "organization",
            "product",
            "product_sku",
            "product_name",
            "performed_by",
            "performed_by_email",
            "movement_type",
            "quantity_delta",
            "balance_after",
            "reference_type",
            "reference_id",
            "reason",
            "created_at",
        ]


class InventoryValuationSerializer(serializers.Serializer):
    """Inventory valuation summary schema."""

    total_skus = serializers.IntegerField()
    total_units = serializers.IntegerField()
    total_cost_value = serializers.CharField()
    total_retail_value = serializers.CharField()
    low_stock_count = serializers.IntegerField()
