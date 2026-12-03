"""Supplier, SupplierProduct, and PurchaseRecord models."""
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from common.models import OrganizationScopedModel


class Supplier(OrganizationScopedModel):
    """Vendor supplying catalog products."""

    name = models.CharField(max_length=150)
    contact_person = models.CharField(max_length=120, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    address = models.TextField(blank=True)
    lead_time_days = models.PositiveIntegerField(default=7)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta(OrganizationScopedModel.Meta):
        db_table = "suppliers"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "email"],
                condition=~Q(email=""),
                name="uniq_supplier_email_per_org",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "is_active", "name"]),
        ]

    def __str__(self) -> str:
        return self.name


class SupplierProduct(OrganizationScopedModel):
    """Links suppliers to products with supplier-specific SKU and cost."""

    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, related_name="supplier_products")
    product = models.ForeignKey("catalog.Product", on_delete=models.CASCADE, related_name="product_suppliers")
    supplier_sku = models.CharField(max_length=64, blank=True)
    unit_cost = models.DecimalField(max_digits=14, decimal_places=2)
    is_preferred = models.BooleanField(default=False)

    class Meta(OrganizationScopedModel.Meta):
        db_table = "supplier_products"
        constraints = [
            models.UniqueConstraint(
                fields=["supplier", "product"],
                name="uniq_supplier_product_link",
            ),
            models.CheckConstraint(
                condition=Q(unit_cost__gte=Decimal("0.00")),
                name="chk_supplier_product_non_negative_cost",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.supplier.name} -> {self.product.sku}"


class PurchaseRecord(OrganizationScopedModel):
    """Restock purchase record from a supplier."""

    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="purchases")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="purchases")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="purchase_records",
    )
    quantity = models.PositiveIntegerField()
    unit_cost = models.DecimalField(max_digits=14, decimal_places=2)
    total_cost = models.DecimalField(max_digits=14, decimal_places=2)
    reference_no = models.CharField(max_length=64, blank=True)
    purchased_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta(OrganizationScopedModel.Meta):
        db_table = "purchase_records"
        ordering = ["-purchased_at"]
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gt=0), name="chk_purchase_qty_positive"),
            models.CheckConstraint(condition=Q(unit_cost__gte=Decimal("0.00")), name="chk_purchase_cost_non_neg"),
        ]

    def __str__(self) -> str:
        return f"PO {self.reference_no or self.id} ({self.product.sku} x{self.quantity})"
