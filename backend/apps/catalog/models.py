"""Category and Product models."""
from decimal import Decimal

from django.db import models
from django.db.models import Q

from common.models import OrganizationScopedModel


class ProductStatus(models.TextChoices):
    """Lifecycle status for catalog products."""

    ACTIVE = "ACTIVE", "Active"
    INACTIVE = "INACTIVE", "Inactive"
    DISCONTINUED = "DISCONTINUED", "Discontinued"


class Category(OrganizationScopedModel):
    """Hierarchical product category scoped to an organization."""

    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="children",
    )
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta(OrganizationScopedModel.Meta):
        db_table = "categories"
        verbose_name_plural = "categories"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "slug"],
                name="uniq_category_slug_per_org",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "is_active", "name"]),
        ]

    def __str__(self) -> str:
        return self.name


class Product(OrganizationScopedModel):
    """Catalog product with SKU, cost/selling pricing, and status."""

    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="products",
    )
    sku = models.CharField(max_length=64, db_index=True)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    cost_price = models.DecimalField(max_digits=14, decimal_places=2)
    selling_price = models.DecimalField(max_digits=14, decimal_places=2)
    status = models.CharField(
        max_length=20,
        choices=ProductStatus.choices,
        default=ProductStatus.ACTIVE,
        db_index=True,
    )
    reorder_level = models.PositiveIntegerField(default=10)
    unit = models.CharField(max_length=30, default="unit")

    class Meta(OrganizationScopedModel.Meta):
        db_table = "products"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "sku"],
                name="uniq_product_sku_per_org",
            ),
            models.CheckConstraint(
                condition=Q(cost_price__gte=Decimal("0.00")) & Q(selling_price__gte=Decimal("0.00")),
                name="chk_product_non_negative_prices",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "status", "name"]),
            models.Index(fields=["organization", "category"]),
        ]

    def __str__(self) -> str:
        return f"{self.sku} - {self.name}"
