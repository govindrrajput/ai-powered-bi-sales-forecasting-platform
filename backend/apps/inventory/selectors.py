"""Read-only selectors for inventory alerts and valuation."""
from decimal import Decimal
from typing import Any

from django.db.models import DecimalField, ExpressionWrapper, F, Sum
from django.db.models.functions import Coalesce

from apps.inventory.models import Inventory


def get_low_stock_queryset(organization_id):
    """Return inventory rows at or below their low-stock threshold."""
    return (
        Inventory.objects.for_organization(organization_id)
        .select_related("product", "product__category")
        .filter(quantity_on_hand__lte=F("low_stock_threshold"))
        .order_by("quantity_on_hand", "product__name")
    )


def get_inventory_valuation(organization_id) -> dict[str, Any]:
    """Calculate total inventory cost value, retail value, and low-stock summary."""
    qs = Inventory.objects.for_organization(organization_id).select_related("product")

    cost_expr = ExpressionWrapper(
        F("quantity_on_hand") * F("product__cost_price"),
        output_field=DecimalField(max_digits=18, decimal_places=2),
    )
    retail_expr = ExpressionWrapper(
        F("quantity_on_hand") * F("product__selling_price"),
        output_field=DecimalField(max_digits=18, decimal_places=2),
    )

    agg = qs.aggregate(
        total_units=Coalesce(Sum("quantity_on_hand"), 0),
        total_cost_value=Coalesce(Sum(cost_expr), Decimal("0.00")),
        total_retail_value=Coalesce(Sum(retail_expr), Decimal("0.00")),
    )

    return {
        "total_skus": qs.count(),
        "total_units": int(agg["total_units"]),
        "total_cost_value": str(agg["total_cost_value"].quantize(Decimal("0.01"))),
        "total_retail_value": str(agg["total_retail_value"].quantize(Decimal("0.01"))),
        "low_stock_count": qs.filter(quantity_on_hand__lte=F("low_stock_threshold")).count(),
    }
