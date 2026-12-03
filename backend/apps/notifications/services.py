"""Notification creation, email dispatch, and scheduled summary services."""
from datetime import timedelta
import logging
from typing import Any

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import RoleCode
from apps.analytics.services import get_sales_analytics
from apps.inventory.selectors import get_low_stock_queryset
from apps.notifications.models import Notification, NotificationType
from apps.organizations.models import Organization

logger = logging.getLogger(__name__)
User = get_user_model()


def _org_manager_and_admin_users(organization_id) -> list[User]:
    return list(
        User.objects.filter(
            organization_id=organization_id,
            is_active=True,
            user_roles__role__code__in=[RoleCode.COMPANY_ADMIN, RoleCode.MANAGER],
        ).distinct()
    )


def create_notification(
    *,
    organization,
    recipient: User,
    notification_type: str,
    title: str,
    message: str,
    metadata: dict[str, Any] | None = None,
    send_email: bool = False,
) -> Notification:
    """Create a notification record and optionally send an email."""
    email_sent = False
    if send_email and recipient.email:
        try:
            send_mail(
                subject=f"[{organization.name}] {title}",
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[recipient.email],
                fail_silently=False,
            )
            email_sent = True
        except Exception as exc:
            logger.warning("Email delivery failed for %s: %s", recipient.email, exc)

    return Notification.objects.create(
        organization=organization,
        recipient=recipient,
        notification_type=notification_type,
        title=title,
        message=message,
        email_sent=email_sent,
        metadata=metadata or {},
    )


def notify_low_stock_for_product(*, organization_id, product_id, sku: str, product_name: str, qty: int, threshold: int) -> int:
    """Send low-stock notifications to organization admins and managers."""
    org = Organization.objects.get(id=organization_id)
    recipients = _org_manager_and_admin_users(organization_id)
    created = 0
    for user in recipients:
        create_notification(
            organization=org,
            recipient=user,
            notification_type=NotificationType.LOW_STOCK,
            title=f"Low Stock Alert: {sku}",
            message=(
                f"Product '{product_name}' (SKU: {sku}) currently has {qty} unit(s) on hand, "
                f"which is at or below the reorder threshold of {threshold}."
            ),
            metadata={"product_id": str(product_id), "sku": sku, "quantity_on_hand": qty},
            send_email=True,
        )
        created += 1
    return created


def notify_order_event(*, order, title: str, message: str) -> int:
    """Notify order creator and org admins/managers about an order update."""
    recipients_map: dict[str, User] = {str(u.id): u for u in _org_manager_and_admin_users(order.organization_id)}
    if order.created_by and order.created_by.is_active:
        recipients_map[str(order.created_by_id)] = order.created_by

    created = 0
    for user in recipients_map.values():
        create_notification(
            organization=order.organization,
            recipient=user,
            notification_type=NotificationType.ORDER_UPDATE,
            title=title,
            message=message,
            metadata={"order_id": str(order.id), "order_number": order.order_number, "status": order.status},
            send_email=True,
        )
        created += 1
    return created


def scan_organization_low_stock(organization_id) -> int:
    """Scan all low-stock inventory items for an organization and notify managers/admins."""
    low_items = list(get_low_stock_queryset(organization_id))
    if not low_items:
        return 0
    org = Organization.objects.get(id=organization_id)
    recipients = _org_manager_and_admin_users(organization_id)
    if not recipients:
        return 0

    lines = [
        f"- {inv.product.sku} ({inv.product.name}): {inv.quantity_on_hand} left (min {inv.low_stock_threshold})"
        for inv in low_items
    ]
    summary_text = "The following items require restocking:\n\n" + "\n".join(lines)
    created = 0
    for user in recipients:
        create_notification(
            organization=org,
            recipient=user,
            notification_type=NotificationType.LOW_STOCK,
            title=f"Inventory Low-Stock Summary ({len(low_items)} item(s))",
            message=summary_text,
            metadata={"low_stock_count": len(low_items)},
            send_email=True,
        )
        created += 1
    return created


def send_scheduled_sales_summary(organization_id, days: int = 7) -> int:
    """Compute recent sales analytics and deliver a scheduled summary email + notification."""
    org = Organization.objects.get(id=organization_id)
    end_date = timezone.now().date()
    start_date = end_date - timedelta(days=days - 1)
    analytics = get_sales_analytics(
        organization_id=organization_id,
        granularity="daily",
        start_date=start_date,
        end_date=end_date,
    )
    summary = analytics["summary"]
    recipients = _org_manager_and_admin_users(organization_id)
    created = 0
    for user in recipients:
        create_notification(
            organization=org,
            recipient=user,
            notification_type=NotificationType.SALES_SUMMARY,
            title=f"{days}-Day Sales Summary ({start_date} to {end_date})",
            message=(
                f"Sales performance for {org.name} ({start_date} to {end_date}):\n"
                f"- Total Revenue: {org.currency} {summary['total_revenue']:.2f}\n"
                f"- Total Orders: {summary['total_orders']}\n"
                f"- Average Order Value: {org.currency} {summary['average_order_value']:.2f}\n"
                f"- Revenue Growth vs Prior Period: {summary['revenue_growth_pct']}%"
            ),
            metadata=summary,
            send_email=True,
        )
        created += 1
    return created


@transaction.atomic
def mark_notification_read(*, notification: Notification) -> Notification:
    if not notification.is_read:
        notification.is_read = True
        notification.save(update_fields=["is_read", "updated_at"])
    return notification


@transaction.atomic
def mark_all_notifications_read(*, user: User) -> int:
    return Notification.objects.filter(
        recipient=user,
        organization_id=user.organization_id,
        is_read=False,
    ).update(is_read=True)
