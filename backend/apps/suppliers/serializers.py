"""Serializers for Suppliers, SupplierProducts, and PurchaseRecords."""
from rest_framework import serializers

from apps.suppliers.models import PurchaseRecord, Supplier, SupplierProduct


class SupplierSerializer(serializers.ModelSerializer):
    """Serializer for supplier profiles."""

    class Meta:
        model = Supplier
        fields = [
            "id",
            "organization",
            "name",
            "contact_person",
            "email",
            "phone",
            "address",
            "lead_time_days",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "organization", "created_at", "updated_at"]


class SupplierProductSerializer(serializers.ModelSerializer):
    """Serializer for supplier-product catalog links."""

    product_sku = serializers.CharField(source="product.sku", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = SupplierProduct
        fields = [
            "id",
            "supplier",
            "product",
            "product_sku",
            "product_name",
            "supplier_sku",
            "unit_cost",
            "is_preferred",
            "created_at",
        ]
        read_only_fields = ["id", "supplier", "created_at"]


class PurchaseRecordSerializer(serializers.ModelSerializer):
    """Serializer for purchase records."""

    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = PurchaseRecord
        fields = [
            "id",
            "organization",
            "supplier",
            "supplier_name",
            "product",
            "product_sku",
            "product_name",
            "quantity",
            "unit_cost",
            "total_cost",
            "reference_no",
            "purchased_at",
            "created_at",
        ]
        read_only_fields = ["id", "organization", "total_cost", "created_at"]
