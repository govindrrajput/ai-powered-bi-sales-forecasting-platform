"""Serializers for Orders, OrderItems, and Payments."""
from decimal import Decimal

from rest_framework import serializers

from apps.orders.models import Order, OrderItem, OrderStatus, Payment, PaymentMethod


class OrderItemSerializer(serializers.ModelSerializer):
    """Read-only order line item representation."""

    product_sku = serializers.CharField(source="product.sku", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = OrderItem
        fields = [
            "id",
            "product",
            "product_sku",
            "product_name",
            "quantity",
            "unit_price",
            "unit_cost",
            "discount_amount",
            "line_total",
        ]


class PaymentSerializer(serializers.ModelSerializer):
    """Payment transaction serializer."""

    class Meta:
        model = Payment
        fields = [
            "id",
            "order",
            "amount",
            "method",
            "status",
            "transaction_ref",
            "paid_at",
            "created_at",
        ]
        read_only_fields = ["id", "order", "status", "paid_at", "created_at"]


class OrderListSerializer(serializers.ModelSerializer):
    """Summary serializer for order lists and customer order history."""

    customer_name = serializers.CharField(source="customer.name", read_only=True)
    item_count = serializers.IntegerField(source="items.count", read_only=True)

    class Meta:
        model = Order
        fields = [
            "id",
            "order_number",
            "customer",
            "customer_name",
            "status",
            "payment_status",
            "subtotal",
            "discount_amount",
            "tax_amount",
            "total_amount",
            "item_count",
            "ordered_at",
            "created_at",
        ]


class OrderDetailSerializer(serializers.ModelSerializer):
    """Detailed order serializer with items and payments."""

    customer_name = serializers.CharField(source="customer.name", read_only=True)
    items = OrderItemSerializer(many=True, read_only=True)
    payments = PaymentSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = [
            "id",
            "organization",
            "order_number",
            "customer",
            "customer_name",
            "status",
            "payment_status",
            "subtotal",
            "discount_amount",
            "tax_rate",
            "tax_amount",
            "total_amount",
            "notes",
            "ordered_at",
            "items",
            "payments",
            "created_at",
            "updated_at",
        ]


class OrderItemInputSerializer(serializers.Serializer):
    """Input line item payload for order creation."""

    product_id = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1)
    discount_amount = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, default=Decimal("0.00"), min_value=Decimal("0.00")
    )


class OrderCreateSerializer(serializers.Serializer):
    """Payload for creating a multi-item order."""

    customer_id = serializers.UUIDField()
    items = OrderItemInputSerializer(many=True, allow_empty=False)
    discount_amount = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, default=Decimal("0.00"), min_value=Decimal("0.00")
    )
    tax_rate = serializers.DecimalField(
        max_digits=7,
        decimal_places=4,
        required=False,
        default=Decimal("0.0000"),
        min_value=Decimal("0.0000"),
        max_value=Decimal("100.0000"),
    )
    status = serializers.ChoiceField(
        choices=[OrderStatus.PENDING, OrderStatus.CONFIRMED],
        required=False,
        default=OrderStatus.CONFIRMED,
    )
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    ordered_at = serializers.DateTimeField(required=False, allow_null=True)


class OrderStatusUpdateSerializer(serializers.Serializer):
    """Payload to update an order's lifecycle status."""

    status = serializers.ChoiceField(choices=OrderStatus.choices)


class PaymentCreateSerializer(serializers.Serializer):
    """Payload to record a payment against an order."""

    amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=Decimal("0.01"))
    method = serializers.ChoiceField(choices=PaymentMethod.choices, default=PaymentMethod.CARD)
    transaction_ref = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
