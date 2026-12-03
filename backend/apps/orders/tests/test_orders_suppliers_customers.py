"""Tests for suppliers, purchases, customers, orders, rollbacks, payments, and PDF invoices."""
from decimal import Decimal

import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.services import register_organization_and_admin
from apps.catalog.models import Category
from apps.catalog.services import create_product
from apps.customers.models import CustomerSegment
from apps.inventory.models import Inventory
from apps.orders.models import OrderStatus, PaymentStatus


@pytest.mark.django_db
def test_suppliers_purchases_customers_orders_payments_and_invoice() -> None:
    org_a_user, tokens_a = register_organization_and_admin(
        organization_name="Commerce One",
        email="owner@commerce1.test",
        password="CommercePass123!",
        first_name="Owen",
        last_name="Owner",
    )
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens_a['access']}")

    cat = Category.objects.create(organization=org_a_user.organization, name="Office", slug="office")
    prod1 = create_product(
        organization=org_a_user.organization,
        data={
            "category": cat,
            "sku": "CHAIR-01",
            "name": "Ergonomic Chair",
            "cost_price": Decimal("120.00"),
            "selling_price": Decimal("250.00"),
            "reorder_level": 5,
        },
        initial_stock=10,
        actor=org_a_user,
    )
    prod2 = create_product(
        organization=org_a_user.organization,
        data={
            "category": cat,
            "sku": "DESK-01",
            "name": "Standing Desk",
            "cost_price": Decimal("200.00"),
            "selling_price": Decimal("400.00"),
            "reorder_level": 3,
        },
        initial_stock=2,
        actor=org_a_user,
    )

    # Supplier + link + purchase restock (+5 desks -> 7 desks)
    sup_resp = client.post(
        reverse("supplier-list"),
        {"name": "Global Furniture Co", "email": "sales@globalfurn.test", "lead_time_days": 5},
        format="json",
    )
    assert sup_resp.status_code == status.HTTP_201_CREATED
    sup_id = sup_resp.json()["data"]["id"]

    link_resp = client.post(
        reverse("supplier-products", kwargs={"pk": sup_id}),
        {"product": str(prod2.id), "unit_cost": "195.00", "is_preferred": True},
        format="json",
    )
    assert link_resp.status_code == status.HTTP_201_CREATED

    pur_resp = client.post(
        reverse("purchase-list"),
        {
            "supplier": sup_id,
            "product": str(prod2.id),
            "quantity": 5,
            "unit_cost": "195.00",
            "reference_no": "PO-1001",
        },
        format="json",
    )
    assert pur_resp.status_code == status.HTTP_201_CREATED
    assert pur_resp.json()["data"]["total_cost"] == "975.00"
    assert Inventory.objects.get(product=prod2).quantity_on_hand == 7

    # Create customer
    cust_resp = client.post(
        reverse("customer-list"),
        {"name": "Jane Buyer", "email": "jane@buyer.test", "company_name": "Buyer LLC"},
        format="json",
    )
    assert cust_resp.status_code == status.HTTP_201_CREATED
    cust_id = cust_resp.json()["data"]["id"]

    # Transaction rollback check: order fails because prod2 only has 7 and we ask for 20;
    # prod1 stock (10) MUST remain untouched!
    bad_order = client.post(
        reverse("order-list"),
        {
            "customer_id": cust_id,
            "items": [
                {"product_id": str(prod1.id), "quantity": 2},
                {"product_id": str(prod2.id), "quantity": 20},
            ],
        },
        format="json",
    )
    assert bad_order.status_code == status.HTTP_409_CONFLICT
    assert Inventory.objects.get(product=prod1).quantity_on_hand == 10
    assert Inventory.objects.get(product=prod2).quantity_on_hand == 7

    # Valid multi-item order with discount and 10% tax:
    # (2 * 250 = 500) + (1 * 400 = 400) = 900 subtotal
    # discount 100 -> 800 taxable -> 10% tax = 80 -> total 880.00
    order_resp = client.post(
        reverse("order-list"),
        {
            "customer_id": cust_id,
            "items": [
                {"product_id": str(prod1.id), "quantity": 2},
                {"product_id": str(prod2.id), "quantity": 1},
            ],
            "discount_amount": "100.00",
            "tax_rate": "10.00",
        },
        format="json",
    )
    assert order_resp.status_code == status.HTTP_201_CREATED
    order_data = order_resp.json()["data"]
    order_id = order_data["id"]
    assert order_data["subtotal"] == "900.00"
    assert order_data["tax_amount"] == "80.00"
    assert order_data["total_amount"] == "880.00"
    assert Inventory.objects.get(product=prod1).quantity_on_hand == 8
    assert Inventory.objects.get(product=prod2).quantity_on_hand == 6

    # Partial payment -> PARTIAL, overpayment -> 400, remaining payment -> PAID
    p1 = client.post(
        reverse("order-payments", kwargs={"pk": order_id}),
        {"amount": "400.00", "method": "CARD"},
        format="json",
    )
    assert p1.status_code == status.HTTP_201_CREATED
    assert client.get(reverse("order-detail", kwargs={"pk": order_id})).json()["data"]["payment_status"] == PaymentStatus.PARTIAL

    overpay = client.post(
        reverse("order-payments", kwargs={"pk": order_id}),
        {"amount": "500.00", "method": "CARD"},
        format="json",
    )
    assert overpay.status_code == status.HTTP_400_BAD_REQUEST

    p2 = client.post(
        reverse("order-payments", kwargs={"pk": order_id}),
        {"amount": "480.00", "method": "BANK_TRANSFER"},
        format="json",
    )
    assert p2.status_code == status.HTTP_201_CREATED
    assert client.get(reverse("order-detail", kwargs={"pk": order_id})).json()["data"]["payment_status"] == PaymentStatus.PAID

    # PDF Invoice generation
    inv_resp = client.get(reverse("order-invoice", kwargs={"pk": order_id}))
    assert inv_resp.status_code == status.HTTP_200_OK
    assert inv_resp["Content-Type"] == "application/pdf"
    assert inv_resp.content.startswith(b"%PDF")

    # Second order upgrades customer to REGULAR (repeat customer)
    order2 = client.post(
        reverse("order-list"),
        {
            "customer_id": cust_id,
            "items": [{"product_id": str(prod1.id), "quantity": 1}],
        },
        format="json",
    )
    assert order2.status_code == status.HTTP_201_CREATED
    cust_detail = client.get(reverse("customer-detail", kwargs={"pk": cust_id})).json()["data"]
    assert cust_detail["total_orders"] == 2
    assert cust_detail["is_repeat_customer"] is True
    assert cust_detail["segment"] == CustomerSegment.REGULAR

    # Cancelling order2 restores prod1 stock (from 7 back to 8)
    cancel_resp = client.post(
        reverse("order-update-status", kwargs={"pk": order2.json()["data"]["id"]}),
        {"status": OrderStatus.CANCELLED},
        format="json",
    )
    assert cancel_resp.status_code == status.HTTP_200_OK
    assert Inventory.objects.get(product=prod1).quantity_on_hand == 8

    # Cross-organization isolation check: Org B cannot see Org A's order or customer
    _, tokens_b = register_organization_and_admin(
        organization_name="Rival Corp",
        email="rival@corp.test",
        password="RivalPassword123!",
        first_name="Rival",
        last_name="Admin",
    )
    client_b = APIClient()
    client_b.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens_b['access']}")
    assert client_b.get(reverse("order-detail", kwargs={"pk": order_id})).status_code == status.HTTP_404_NOT_FOUND
    assert client_b.get(reverse("customer-detail", kwargs={"pk": cust_id})).status_code == status.HTTP_404_NOT_FOUND
