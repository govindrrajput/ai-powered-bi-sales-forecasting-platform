"""Order, OrderItem, and Payment models."""
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from common.models import BaseModel, OrganizationScopedModel


class OrderStatus(models.TextChoices):
    """Order lifecycle states."""

    PENDING = "PENDING", "Pending"
    CONFIRMED = "CONFIRMED", "Confirmed"
    PROCESSING = "PROCESSING", "Processing"
    SHIPPED = "SHIPPED", "Shipped"
    DELIVERED = "DELIVERED", "Delivered"
    CANCELLED = "CANCELLED", "Cancelled"


class PaymentStatus(models.TextChoices):
    """Order payment settlement status."""

    UNPAID = "UNPAID", "Unpaid"
    PARTIAL = "PARTIAL", "Partially Paid"
    PAID = "PAID", "Paid"
    REFUNDED = "REFUNDED", "Refunded"


class PaymentMethod(models.TextChoices):
    """Supported payment channels."""

    CARD = "CARD", "Card"
    BANK_TRANSFER = "BANK_TRANSFER", "Bank Transfer"
    CASH = "CASH", "Cash"
    ONLINE = "ONLINE", "Online"
    OTHER = "OTHER", "Other"


class PaymentRecordStatus(models.TextChoices):
    """Status of an individual payment transaction."""

    COMPLETED = "COMPLETED", "Completed"
    PENDING = "PENDING", "Pending"
    FAILED = "FAILED", "Failed"
    REFUNDED = "REFUNDED", "Refunded"


class Order(OrganizationScopedModel):
    """Customer sales order with server-computed totals and taxes."""

    customer = models.ForeignKey(
        "customers.Customer",
        on_delete=models.PROTECT,
        related_name="orders",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_orders",
    )
    order_number = models.CharField(max_length=40, db_index=True)
    status = models.CharField(
        max_length=20,
        choices=OrderStatus.choices,
        default=OrderStatus.CONFIRMED,
        db_index=True,
    )
    payment_status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.UNPAID,
        db_index=True,
    )
    subtotal = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    discount_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    tax_rate = models.DecimalField(max_digits=7, decimal_places=4, default=Decimal("0.0000"))
    tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    notes = models.TextField(blank=True)
    ordered_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta(OrganizationScopedModel.Meta):
        db_table = "orders"
        ordering = ["-ordered_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "order_number"],
                name="uniq_order_number_per_org",
            ),
            models.CheckConstraint(
                condition=Q(total_amount__gte=Decimal("0.00")) & Q(discount_amount__gte=Decimal("0.00")),
                name="chk_order_non_negative_totals",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "ordered_at"]),
            models.Index(fields=["organization", "status", "ordered_at"]),
            models.Index(fields=["organization", "customer", "ordered_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.order_number} ({self.status})"


class OrderItem(BaseModel):
    """Line item belonging to an Order, snapshotting price & cost at time of sale."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.PROTECT,
        related_name="order_items",
    )
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)
    unit_cost = models.DecimalField(max_digits=14, decimal_places=2)
    discount_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    line_total = models.DecimalField(max_digits=14, decimal_places=2)

    class Meta(BaseModel.Meta):
        db_table = "order_items"
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["order", "product"],
                name="uniq_product_per_order",
            ),
            models.CheckConstraint(condition=Q(quantity__gt=0), name="chk_order_item_qty_positive"),
            models.CheckConstraint(
                condition=Q(unit_price__gte=Decimal("0.00")) & Q(line_total__gte=Decimal("0.00")),
                name="chk_order_item_non_negative_amounts",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.order.order_number} - {self.product.sku} x{self.quantity}"


class Payment(OrganizationScopedModel):
    """Payment transaction recorded against an Order."""

    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="payments")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recorded_payments",
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    method = models.CharField(
        max_length=20,
        choices=PaymentMethod.choices,
        default=PaymentMethod.CARD,
    )
    status = models.CharField(
        max_length=20,
        choices=PaymentRecordStatus.choices,
        default=PaymentRecordStatus.COMPLETED,
    )
    transaction_ref = models.CharField(max_length=100, blank=True)
    paid_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta(OrganizationScopedModel.Meta):
        db_table = "payments"
        ordering = ["-paid_at"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=Decimal("0.00")), name="chk_payment_amount_positive"),
        ]
        indexes = [
            models.Index(fields=["organization", "order", "paid_at"]),
        ]

    def __str__(self) -> str:
        return f"Payment {self.amount} for {self.order.order_number}"
