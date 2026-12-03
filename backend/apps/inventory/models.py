"""Inventory and immutable StockMovement models."""
from django.conf import settings
from django.db import models
from django.db.models import Q

from common.models import OrganizationScopedModel


class MovementType(models.TextChoices):
    """Stock movement classification."""

    IN = "IN", "Stock In"
    OUT = "OUT", "Stock Out"
    ADJUSTMENT = "ADJUSTMENT", "Adjustment"


class Inventory(OrganizationScopedModel):
    """Current inventory levels per product."""

    product = models.OneToOneField(
        "catalog.Product",
        on_delete=models.PROTECT,
        related_name="inventory",
    )
    quantity_on_hand = models.PositiveIntegerField(default=0)
    reserved_quantity = models.PositiveIntegerField(default=0)
    low_stock_threshold = models.PositiveIntegerField(default=10)

    class Meta(OrganizationScopedModel.Meta):
        db_table = "inventory"
        verbose_name_plural = "inventories"
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity_on_hand__gte=0) & Q(reserved_quantity__gte=0),
                name="chk_inventory_non_negative_quantities",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "quantity_on_hand"]),
        ]

    @property
    def is_low_stock(self) -> bool:
        return self.quantity_on_hand <= self.low_stock_threshold

    def __str__(self) -> str:
        return f"{self.product.sku}: {self.quantity_on_hand}"


class StockMovement(OrganizationScopedModel):
    """Append-only ledger recording every stock level change."""

    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.PROTECT,
        related_name="stock_movements",
    )
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_movements",
    )
    movement_type = models.CharField(
        max_length=20,
        choices=MovementType.choices,
        db_index=True,
    )
    quantity_delta = models.IntegerField()
    balance_after = models.PositiveIntegerField()
    reference_type = models.CharField(max_length=50, blank=True)
    reference_id = models.CharField(max_length=64, blank=True)
    reason = models.CharField(max_length=255, blank=True)

    class Meta(OrganizationScopedModel.Meta):
        db_table = "stock_movements"
        indexes = [
            models.Index(fields=["organization", "product", "created_at"]),
            models.Index(fields=["organization", "movement_type", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.product.sku} ({self.movement_type} {self.quantity_delta:+d} -> {self.balance_after})"
