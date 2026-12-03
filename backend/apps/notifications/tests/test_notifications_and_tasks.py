"""Tests for notifications, low-stock & order event triggers, scheduled tasks, and user isolation."""
from decimal import Decimal

import pytest
from django.core import mail
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleCode
from apps.accounts.services import create_org_user, issue_jwt_tokens, register_organization_and_admin
from apps.catalog.models import Category
from apps.catalog.services import create_product
from apps.customers.models import Customer
from apps.inventory.models import MovementType
from apps.inventory.services import record_stock_movement
from apps.notifications.models import Notification, NotificationType
from apps.notifications.tasks import scheduled_low_stock_scan_task, scheduled_sales_summary_task
from apps.orders.services import create_order


@pytest.mark.django_db(transaction=True)
def test_low_stock_and_order_notifications_with_email_and_isolation() -> None:
    admin_user, tokens = register_organization_and_admin(
        organization_name="Notify Org",
        email="notify@org.test",
        password="NotifyPassword123!",
        first_name="Nina",
        last_name="Admin",
    )
    org = admin_user.organization
    employee = create_org_user(
        organization=org,
        data={"email": "staff@org.test", "password": "StaffPassword123!", "first_name": "Sam", "last_name": "Staff"},
        role_codes=[RoleCode.EMPLOYEE],
        actor=admin_user,
    )

    cat = Category.objects.create(organization=org, name="Gear", slug="gear")
    prod = create_product(
        organization=org,
        data={
            "category": cat,
            "sku": "GEAR-1",
            "name": "Safety Helmet",
            "cost_price": Decimal("15.00"),
            "selling_price": Decimal("35.00"),
            "reorder_level": 5,
        },
        initial_stock=8,
        actor=admin_user,
    )
    cust = Customer.objects.create(organization=org, name="Chris Buyer", email="chris@buyer.test")

    # Stock-out triggers low-stock alert via on_commit + Celery eager execution (8 - 5 = 3 <= 5)
    record_stock_movement(
        organization=org,
        product=prod,
        movement_type=MovementType.OUT,
        quantity=5,
        actor=admin_user,
        reason="Bulk dispatch",
    )
    assert Notification.objects.filter(
        recipient=admin_user,
        notification_type=NotificationType.LOW_STOCK,
    ).exists()
    assert len(mail.outbox) >= 1

    # Order created by employee notifies employee + admin
    create_order(
        organization=org,
        customer_id=cust.id,
        items=[{"product_id": prod.id, "quantity": 1}],
        actor=employee,
    )
    assert Notification.objects.filter(
        recipient=employee,
        notification_type=NotificationType.ORDER_UPDATE,
    ).exists()

    # Scheduled tasks run cleanly
    assert scheduled_low_stock_scan_task() >= 1
    assert scheduled_sales_summary_task(days=7) >= 1

    # API unread count, list, mark read, and mark all read (strictly scoped to recipient)
    admin_client = APIClient()
    admin_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

    unread_resp = admin_client.get(reverse("notification-unread-count"))
    assert unread_resp.status_code == status.HTTP_200_OK
    assert unread_resp.json()["data"]["unread_count"] >= 3

    list_resp = admin_client.get(reverse("notification-list"))
    assert list_resp.status_code == status.HTTP_200_OK
    first_id = list_resp.json()["data"][0]["id"]

    # Employee cannot read admin's notification
    emp_client = APIClient()
    emp_client.credentials(HTTP_AUTHORIZATION=f"Bearer {issue_jwt_tokens(employee)['access']}")
    assert emp_client.get(reverse("notification-detail", kwargs={"pk": first_id})).status_code == status.HTTP_404_NOT_FOUND

    # Admin marks single + all read
    mark_one = admin_client.patch(reverse("notification-mark-read", kwargs={"pk": first_id}))
    assert mark_one.status_code == status.HTTP_200_OK
    assert mark_one.json()["data"]["is_read"] is True

    mark_all = admin_client.post(reverse("notification-read-all"))
    assert mark_all.status_code == status.HTTP_200_OK
    assert admin_client.get(reverse("notification-unread-count")).json()["data"]["unread_count"] == 0
