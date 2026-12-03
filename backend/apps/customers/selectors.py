"""Customer selectors for spending, repeat status, and segment summaries."""
from decimal import Decimal

from django.db.models import Count, DecimalField, Q, Sum
from django.db.models.functions import Coalesce

from apps.customers.models import Customer


def get_customers_with_metrics(organization_id):
    """Annotate customers with non-cancelled order counts and total spending."""
    return (
        Customer.objects.for_organization(organization_id)
        .annotate(
            total_orders=Count(
                "orders",
                filter=~Q(orders__status="CANCELLED"),
            ),
            total_spent=Coalesce(
                Sum(
                    "orders__total_amount",
                    filter=~Q(orders__status="CANCELLED"),
                ),
                Decimal("0.00"),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
        )
        .order_by("name")
    )


def get_customer_segment_summary(organization_id) -> list[dict]:
    """Return customer counts and revenue totals grouped by segment."""
    qs = get_customers_with_metrics(organization_id)
    rows = (
        qs.values("segment")
        .annotate(
            customer_count=Count("id"),
        )
        .order_by("segment")
    )
    # Compute spend per segment cleanly from annotated objects
    summary_map: dict[str, dict] = {
        row["segment"]: {
            "segment": row["segment"],
            "customer_count": row["customer_count"],
            "total_spent": Decimal("0.00"),
            "repeat_customers": 0,
        }
        for row in rows
    }
    for customer in qs:
        entry = summary_map[customer.segment]
        entry["total_spent"] += customer.total_spent
        if customer.total_orders >= 2:
            entry["repeat_customers"] += 1

    return [
        {
            "segment": item["segment"],
            "customer_count": item["customer_count"],
            "repeat_customers": item["repeat_customers"],
            "total_spent": str(item["total_spent"].quantize(Decimal("0.01"))),
        }
        for item in summary_map.values()
    ]
