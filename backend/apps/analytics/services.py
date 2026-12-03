"""Pandas and NumPy analytics engine for executive KPIs, margins, and comparisons."""
from datetime import date, datetime, timedelta
from typing import Any

from django.utils import timezone
import numpy as np
import pandas as pd

from apps.catalog.models import Product, ProductStatus
from apps.customers.models import Customer
from apps.inventory.selectors import get_low_stock_queryset
from apps.orders.models import Order, OrderItem, OrderStatus


def _parse_date_range(start_date: str | date | None, end_date: str | date | None) -> tuple[date, date]:
    today = timezone.now().date()
    if end_date is None:
        end = today
    elif isinstance(end_date, date):
        end = end_date
    else:
        end = datetime.strptime(end_date, "%Y-%m-%d").date()

    if start_date is None:
        start = end - timedelta(days=29)
    elif isinstance(start_date, date):
        start = start_date
    else:
        start = datetime.strptime(start_date, "%Y-%m-%d").date()

    return start, end


def _orders_dataframe(organization_id, start: date | None = None, end: date | None = None) -> pd.DataFrame:
    qs = Order.objects.for_organization(organization_id).exclude(status=OrderStatus.CANCELLED)
    if start is not None:
        qs = qs.filter(ordered_at__date__gte=start)
    if end is not None:
        qs = qs.filter(ordered_at__date__lte=end)

    rows = list(
        qs.values(
            "id",
            "order_number",
            "customer_id",
            "subtotal",
            "discount_amount",
            "tax_amount",
            "total_amount",
            "ordered_at",
            "status",
            "payment_status",
        )
    )
    if not rows:
        return pd.DataFrame(
            columns=[
                "id",
                "order_number",
                "customer_id",
                "subtotal",
                "discount_amount",
                "tax_amount",
                "total_amount",
                "ordered_at",
                "status",
                "payment_status",
            ]
        )

    df = pd.DataFrame(rows)
    for col in ("subtotal", "discount_amount", "tax_amount", "total_amount"):
        df[col] = df[col].astype(float)
    df["ordered_at"] = pd.to_datetime(df["ordered_at"], utc=True).dt.tz_convert(None)
    return df


def _order_items_dataframe(organization_id, start: date | None = None, end: date | None = None) -> pd.DataFrame:
    qs = (
        OrderItem.objects.filter(order__organization_id=organization_id)
        .exclude(order__status=OrderStatus.CANCELLED)
        .select_related("product", "product__category", "order")
    )
    if start is not None:
        qs = qs.filter(order__ordered_at__date__gte=start)
    if end is not None:
        qs = qs.filter(order__ordered_at__date__lte=end)

    rows = list(
        qs.values(
            "order_id",
            "order__ordered_at",
            "product_id",
            "product__sku",
            "product__name",
            "product__category_id",
            "product__category__name",
            "quantity",
            "unit_price",
            "unit_cost",
            "discount_amount",
            "line_total",
        )
    )
    if not rows:
        return pd.DataFrame(
            columns=[
                "order_id",
                "ordered_at",
                "product_id",
                "sku",
                "product_name",
                "category_id",
                "category_name",
                "quantity",
                "unit_price",
                "unit_cost",
                "discount_amount",
                "line_total",
                "cogs",
                "gross_profit",
            ]
        )

    df = pd.DataFrame(rows).rename(
        columns={
            "order__ordered_at": "ordered_at",
            "product__sku": "sku",
            "product__name": "product_name",
            "product__category_id": "category_id",
            "product__category__name": "category_name",
        }
    )
    for col in ("unit_price", "unit_cost", "discount_amount", "line_total"):
        df[col] = df[col].astype(float)
    df["quantity"] = df["quantity"].astype(int)
    df["ordered_at"] = pd.to_datetime(df["ordered_at"], utc=True).dt.tz_convert(None)
    df["cogs"] = df["quantity"] * df["unit_cost"]
    df["gross_profit"] = df["line_total"] - df["cogs"]
    return df


def _period_key(series: pd.Series, granularity: str) -> pd.Series:
    freq_map = {
        "daily": "D",
        "weekly": "W-MON",
        "monthly": "M",
        "yearly": "Y",
    }
    freq = freq_map.get(granularity, "D")
    if granularity == "daily":
        return series.dt.strftime("%Y-%m-%d")
    if granularity == "monthly":
        return series.dt.strftime("%Y-%m")
    if granularity == "yearly":
        return series.dt.strftime("%Y")
    return series.dt.to_period(freq).dt.start_time.dt.strftime("%Y-%m-%d")


def _compute_growth_pct(current: float, previous: float) -> float:
    if previous == 0:
        return 100.0 if current > 0 else 0.0
    return round(((current - previous) / previous) * 100.0, 2)


def get_sales_analytics(
    *,
    organization_id,
    granularity: str = "daily",
    start_date: str | date | None = None,
    end_date: str | date | None = None,
    compare_start: str | date | None = None,
    compare_end: str | date | None = None,
) -> dict[str, Any]:
    """Compute time-bucketed sales series and period-over-period growth comparison."""
    start, end = _parse_date_range(start_date, end_date)
    df = _orders_dataframe(organization_id, start, end)

    if compare_start and compare_end:
        prev_start, prev_end = _parse_date_range(compare_start, compare_end)
    else:
        span_days = max((end - start).days + 1, 1)
        prev_end = start - timedelta(days=1)
        prev_start = prev_end - timedelta(days=span_days - 1)

    prev_df = _orders_dataframe(organization_id, prev_start, prev_end)

    current_revenue = float(df["total_amount"].sum()) if not df.empty else 0.0
    current_orders = int(len(df))
    current_aov = round(current_revenue / current_orders, 2) if current_orders else 0.0

    prev_revenue = float(prev_df["total_amount"].sum()) if not prev_df.empty else 0.0
    prev_orders = int(len(prev_df))

    series: list[dict[str, Any]] = []
    if not df.empty:
        df["period"] = _period_key(df["ordered_at"], granularity)
        grouped = (
            df.groupby("period", as_index=False)
            .agg(
                revenue=("total_amount", "sum"),
                orders=("id", "count"),
                avg_order_value=("total_amount", "mean"),
            )
            .sort_values("period")
        )
        for row in grouped.to_dict(orient="records"):
            series.append(
                {
                    "period": row["period"],
                    "revenue": round(float(row["revenue"]), 2),
                    "orders": int(row["orders"]),
                    "avg_order_value": round(float(row["avg_order_value"]), 2),
                }
            )

    return {
        "granularity": granularity,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "compare_start_date": prev_start.isoformat(),
        "compare_end_date": prev_end.isoformat(),
        "summary": {
            "total_revenue": round(current_revenue, 2),
            "total_orders": current_orders,
            "average_order_value": current_aov,
            "previous_revenue": round(prev_revenue, 2),
            "previous_orders": prev_orders,
            "revenue_growth_pct": _compute_growth_pct(current_revenue, prev_revenue),
            "orders_growth_pct": _compute_growth_pct(float(current_orders), float(prev_orders)),
        },
        "series": series,
    }


def get_revenue_margin_analytics(
    *,
    organization_id,
    granularity: str = "monthly",
    start_date: str | date | None = None,
    end_date: str | date | None = None,
) -> dict[str, Any]:
    """Analyze gross revenue, COGS, gross profit, and profit margin percentage."""
    start, end = _parse_date_range(start_date, end_date)
    items_df = _order_items_dataframe(organization_id, start, end)

    if items_df.empty:
        return {
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "totals": {
                "gross_revenue": 0.0,
                "cogs": 0.0,
                "gross_profit": 0.0,
                "profit_margin_pct": 0.0,
                "units_sold": 0,
            },
            "series": [],
        }

    total_rev = float(items_df["line_total"].sum())
    total_cogs = float(items_df["cogs"].sum())
    total_profit = float(items_df["gross_profit"].sum())
    margin_pct = round((total_profit / total_rev) * 100.0, 2) if total_rev > 0 else 0.0

    items_df["period"] = _period_key(items_df["ordered_at"], granularity)
    grouped = (
        items_df.groupby("period", as_index=False)
        .agg(
            revenue=("line_total", "sum"),
            cogs=("cogs", "sum"),
            gross_profit=("gross_profit", "sum"),
            units_sold=("quantity", "sum"),
        )
        .sort_values("period")
    )

    series = []
    for row in grouped.to_dict(orient="records"):
        rev = float(row["revenue"])
        profit = float(row["gross_profit"])
        series.append(
            {
                "period": row["period"],
                "revenue": round(rev, 2),
                "cogs": round(float(row["cogs"]), 2),
                "gross_profit": round(profit, 2),
                "profit_margin_pct": round((profit / rev) * 100.0, 2) if rev > 0 else 0.0,
                "units_sold": int(row["units_sold"]),
            }
        )

    return {
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "totals": {
            "gross_revenue": round(total_rev, 2),
            "cogs": round(total_cogs, 2),
            "gross_profit": round(total_profit, 2),
            "profit_margin_pct": margin_pct,
            "units_sold": int(items_df["quantity"].sum()),
        },
        "series": series,
    }


def get_category_performance(
    *,
    organization_id,
    start_date: str | date | None = None,
    end_date: str | date | None = None,
) -> list[dict[str, Any]]:
    """Aggregate revenue, units sold, COGS, and margin by product category."""
    start, end = _parse_date_range(start_date, end_date)
    items_df = _order_items_dataframe(organization_id, start, end)
    if items_df.empty:
        return []

    total_rev = float(items_df["line_total"].sum())
    grouped = (
        items_df.groupby(["category_id", "category_name"], as_index=False)
        .agg(
            revenue=("line_total", "sum"),
            cogs=("cogs", "sum"),
            gross_profit=("gross_profit", "sum"),
            units_sold=("quantity", "sum"),
            order_count=("order_id", "nunique"),
        )
        .sort_values("revenue", ascending=False)
    )

    results = []
    for row in grouped.to_dict(orient="records"):
        rev = float(row["revenue"])
        profit = float(row["gross_profit"])
        results.append(
            {
                "category_id": str(row["category_id"]),
                "category_name": row["category_name"],
                "revenue": round(rev, 2),
                "cogs": round(float(row["cogs"]), 2),
                "gross_profit": round(profit, 2),
                "profit_margin_pct": round((profit / rev) * 100.0, 2) if rev > 0 else 0.0,
                "revenue_share_pct": round((rev / total_rev) * 100.0, 2) if total_rev > 0 else 0.0,
                "units_sold": int(row["units_sold"]),
                "order_count": int(row["order_count"]),
            }
        )
    return results


def get_product_performance(
    *,
    organization_id,
    start_date: str | date | None = None,
    end_date: str | date | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Rank products by revenue, units sold, and profit margin."""
    start, end = _parse_date_range(start_date, end_date)
    items_df = _order_items_dataframe(organization_id, start, end)
    if items_df.empty:
        return []

    grouped = (
        items_df.groupby(["product_id", "sku", "product_name", "category_name"], as_index=False)
        .agg(
            revenue=("line_total", "sum"),
            cogs=("cogs", "sum"),
            gross_profit=("gross_profit", "sum"),
            units_sold=("quantity", "sum"),
            order_count=("order_id", "nunique"),
        )
        .sort_values("revenue", ascending=False)
        .head(limit)
    )

    results = []
    for row in grouped.to_dict(orient="records"):
        rev = float(row["revenue"])
        profit = float(row["gross_profit"])
        results.append(
            {
                "product_id": str(row["product_id"]),
                "sku": row["sku"],
                "product_name": row["product_name"],
                "category_name": row["category_name"],
                "revenue": round(rev, 2),
                "cogs": round(float(row["cogs"]), 2),
                "gross_profit": round(profit, 2),
                "profit_margin_pct": round((profit / rev) * 100.0, 2) if rev > 0 else 0.0,
                "units_sold": int(row["units_sold"]),
                "order_count": int(row["order_count"]),
            }
        )
    return results


def get_customer_buying_patterns(
    *,
    organization_id,
    start_date: str | date | None = None,
    end_date: str | date | None = None,
) -> dict[str, Any]:
    """Analyze repeat purchase behavior, spend distribution, and top buyers."""
    start, end = _parse_date_range(start_date, end_date)
    orders_df = _orders_dataframe(organization_id, start, end)
    total_customers = Customer.objects.for_organization(organization_id).count()

    if orders_df.empty:
        return {
            "total_customers": total_customers,
            "active_buyers_in_period": 0,
            "repeat_buyers_in_period": 0,
            "repeat_buyer_rate_pct": 0.0,
            "avg_orders_per_buyer": 0.0,
            "median_order_value": 0.0,
            "p90_order_value": 0.0,
            "top_customers": [],
        }

    customer_names = {
        str(c["id"]): c["name"]
        for c in Customer.objects.for_organization(organization_id).values("id", "name")
    }

    orders_df["customer_id"] = orders_df["customer_id"].astype(str)
    by_cust = (
        orders_df.groupby("customer_id", as_index=False)
        .agg(
            order_count=("id", "count"),
            total_spent=("total_amount", "sum"),
            avg_order_value=("total_amount", "mean"),
            last_order_at=("ordered_at", "max"),
        )
        .sort_values("total_spent", ascending=False)
    )

    active_buyers = int(len(by_cust))
    repeat_buyers = int((by_cust["order_count"] >= 2).sum())
    order_values = orders_df["total_amount"].to_numpy(dtype=float)

    top_customers = [
        {
            "customer_id": row["customer_id"],
            "customer_name": customer_names.get(row["customer_id"], "Unknown"),
            "order_count": int(row["order_count"]),
            "total_spent": round(float(row["total_spent"]), 2),
            "avg_order_value": round(float(row["avg_order_value"]), 2),
            "last_order_at": row["last_order_at"].strftime("%Y-%m-%d"),
        }
        for row in by_cust.head(10).to_dict(orient="records")
    ]

    return {
        "total_customers": total_customers,
        "active_buyers_in_period": active_buyers,
        "repeat_buyers_in_period": repeat_buyers,
        "repeat_buyer_rate_pct": round((repeat_buyers / active_buyers) * 100.0, 2) if active_buyers else 0.0,
        "avg_orders_per_buyer": round(float(by_cust["order_count"].mean()), 2),
        "median_order_value": round(float(np.median(order_values)), 2),
        "p90_order_value": round(float(np.percentile(order_values, 90)), 2),
        "top_customers": top_customers,
    }


def get_dashboard_summary(
    *,
    organization_id,
    start_date: str | date | None = None,
    end_date: str | date | None = None,
) -> dict[str, Any]:
    """Aggregate all Module 2 executive dashboard metrics in one clean payload."""
    start, end = _parse_date_range(start_date, end_date)
    all_orders_df = _orders_dataframe(organization_id)
    period_sales = get_sales_analytics(
        organization_id=organization_id,
        granularity="daily",
        start_date=start,
        end_date=end,
    )

    today = timezone.now().date()
    month_start = today.replace(day=1)
    monthly_df = _orders_dataframe(organization_id, month_start, today)
    monthly_sales = round(float(monthly_df["total_amount"].sum()), 2) if not monthly_df.empty else 0.0

    total_revenue = round(float(all_orders_df["total_amount"].sum()), 2) if not all_orders_df.empty else 0.0
    total_orders = int(len(all_orders_df))
    aov = round(total_revenue / total_orders, 2) if total_orders > 0 else 0.0

    recent_transactions = list(
        Order.objects.for_organization(organization_id)
        .select_related("customer")
        .order_by("-ordered_at")[:6]
        .values(
            "id",
            "order_number",
            "customer__name",
            "status",
            "payment_status",
            "total_amount",
            "ordered_at",
        )
    )
    formatted_transactions = [
        {
            "id": str(row["id"]),
            "order_number": row["order_number"],
            "customer_name": row["customer__name"],
            "status": row["status"],
            "payment_status": row["payment_status"],
            "total_amount": round(float(row["total_amount"]), 2),
            "ordered_at": row["ordered_at"].isoformat(),
        }
        for row in recent_transactions
    ]

    low_stock_qs = get_low_stock_queryset(organization_id)[:6]
    inventory_alerts = [
        {
            "id": str(inv.id),
            "product_id": str(inv.product_id),
            "sku": inv.product.sku,
            "product_name": inv.product.name,
            "quantity_on_hand": inv.quantity_on_hand,
            "low_stock_threshold": inv.low_stock_threshold,
        }
        for inv in low_stock_qs
    ]

    top_products = get_product_performance(
        organization_id=organization_id,
        start_date=start,
        end_date=end,
        limit=5,
    )

    return {
        "total_revenue": total_revenue,
        "total_orders": total_orders,
        "total_customers": Customer.objects.for_organization(organization_id).count(),
        "total_products": Product.objects.for_organization(organization_id)
        .filter(status=ProductStatus.ACTIVE)
        .count(),
        "average_order_value": aov,
        "monthly_sales": monthly_sales,
        "period_revenue": period_sales["summary"]["total_revenue"],
        "revenue_growth_pct": period_sales["summary"]["revenue_growth_pct"],
        "revenue_trend": period_sales["series"],
        "recent_transactions": formatted_transactions,
        "top_selling_products": top_products,
        "inventory_alerts": inventory_alerts,
    }
