"""Serializers for Customer CRM."""
from decimal import Decimal

from rest_framework import serializers

from apps.customers.models import Customer


class CustomerSerializer(serializers.ModelSerializer):
    """Customer profile with annotated order count, spending, and repeat flag."""

    total_orders = serializers.IntegerField(read_only=True, default=0)
    total_spent = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True, default=Decimal("0.00"))
    is_repeat_customer = serializers.SerializerMethodField()

    class Meta:
        model = Customer
        fields = [
            "id",
            "organization",
            "name",
            "email",
            "phone",
            "company_name",
            "address",
            "segment",
            "notes",
            "is_active",
            "total_orders",
            "total_spent",
            "is_repeat_customer",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "organization", "created_at", "updated_at"]

    def get_is_repeat_customer(self, obj: Customer) -> bool:
        return getattr(obj, "total_orders", 0) >= 2


class CustomerSegmentSummarySerializer(serializers.Serializer):
    """Segment aggregation output."""

    segment = serializers.CharField()
    customer_count = serializers.IntegerField()
    repeat_customers = serializers.IntegerField()
    total_spent = serializers.CharField()
