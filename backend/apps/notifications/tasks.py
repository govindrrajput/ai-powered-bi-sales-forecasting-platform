"""Celery tasks for asynchronous notifications and scheduled summaries."""
from celery import shared_task

from apps.notifications.services import (
    notify_low_stock_for_product,
    notify_order_event,
    scan_organization_low_stock,
    send_scheduled_sales_summary,
)
from apps.orders.models import Order
from apps.organizations.models import Organization


@shared_task(name="apps.notifications.tasks.dispatch_low_stock_alert_task")
def dispatch_low_stock_alert_task(
    organization_id: str,
    product_id: str,
    sku: str,
    product_name: str,
    qty: int,
    threshold: int,
) -> int:
    return notify_low_stock_for_product(
        organization_id=organization_id,
        product_id=product_id,
        sku=sku,
        product_name=product_name,
        qty=qty,
        threshold=threshold,
    )


@shared_task(name="apps.notifications.tasks.dispatch_order_notification_task")
def dispatch_order_notification_task(order_id: str, title: str, message: str) -> int:
    order = Order.objects.select_related("organization", "created_by").get(id=order_id)
    return notify_order_event(order=order, title=title, message=message)


@shared_task(name="apps.notifications.tasks.scheduled_low_stock_scan_task")
def scheduled_low_stock_scan_task() -> int:
    total = 0
    for org_id in Organization.objects.filter(is_active=True).values_list("id", flat=True):
        total += scan_organization_low_stock(org_id)
    return total


@shared_task(name="apps.notifications.tasks.scheduled_sales_summary_task")
def scheduled_sales_summary_task(days: int = 7) -> int:
    total = 0
    for org_id in Organization.objects.filter(is_active=True).values_list("id", flat=True):
        total += send_scheduled_sales_summary(org_id, days=days)
    return total
