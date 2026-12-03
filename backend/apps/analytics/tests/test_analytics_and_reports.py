"""Tests for Pandas/NumPy BI analytics, executive dashboard, and CSV/XLSX/PDF report exports."""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleCode
from apps.accounts.services import create_org_user, issue_jwt_tokens, register_organization_and_admin
from apps.catalog.models import Category
from apps.catalog.services import create_product, update_product
from apps.customers.models import Customer
from apps.orders.services import create_order


@pytest.mark.django_db
def test_bi_analytics_margins_dashboard_and_exports() -> None:
    admin_user, tokens = register_organization_and_admin(
        organization_name="Insight Corp",
        email="insight@corp.test",
        password="InsightPassword123!",
        first_name="Ivy",
        last_name="Admin",
    )
    org = admin_user.organization

    cat_elec = Category.objects.create(organization=org, name="Electronics", slug="electronics")
    cat_acc = Category.objects.create(organization=org, name="Accessories", slug="accessories")

    prod_laptop = create_product(
        organization=org,
        data={
            "category": cat_elec,
            "sku": "LAP-01",
            "name": "Pro Laptop",
            "cost_price": Decimal("600.00"),
            "selling_price": Decimal("1000.00"),
            "reorder_level": 5,
        },
        initial_stock=20,
        actor=admin_user,
    )
    prod_mouse = create_product(
        organization=org,
        data={
            "category": cat_acc,
            "sku": "MOU-01",
            "name": "Ergo Mouse",
            "cost_price": Decimal("20.00"),
            "selling_price": Decimal("50.00"),
            "reorder_level": 15,
        },
        initial_stock=10,  # Triggers low-stock alert
        actor=admin_user,
    )

    cust1 = Customer.objects.create(organization=org, name="Alice Buyer", email="alice@buyer.test")
    cust2 = Customer.objects.create(organization=org, name="Bob Buyer", email="bob@buyer.test")

    now = timezone.now()
    # Order 1 (10 days ago): 1 Laptop ($1000 rev, $600 cost)
    create_order(
        organization=org,
        customer_id=cust1.id,
        items=[{"product_id": prod_laptop.id, "quantity": 1}],
        ordered_at=now - timedelta(days=10),
        actor=admin_user,
    )
    # Order 2 (today): 1 Laptop + 2 Mice ($1100 rev, $640 cost)
    create_order(
        organization=org,
        customer_id=cust1.id,
        items=[
            {"product_id": prod_laptop.id, "quantity": 1},
            {"product_id": prod_mouse.id, "quantity": 2},
        ],
        ordered_at=now,
        actor=admin_user,
    )
    # Order 3 (today): 2 Mice ($100 rev, $40 cost)
    create_order(
        organization=org,
        customer_id=cust2.id,
        items=[{"product_id": prod_mouse.id, "quantity": 2}],
        ordered_at=now,
        actor=admin_user,
    )

    # Update laptop cost price AFTER sales; historical margin must stay anchored to snapshot $600.00!
    update_product(product=prod_laptop, data={"cost_price": Decimal("900.00")}, actor=admin_user)

    analyst = create_org_user(
        organization=org,
        data={"email": "bi@corp.test", "password": "AnalystPass123!", "first_name": "Ben", "last_name": "Bi"},
        role_codes=[RoleCode.BUSINESS_ANALYST],
        actor=admin_user,
    )
    employee = create_org_user(
        organization=org,
        data={"email": "emp@corp.test", "password": "EmployeePass123!", "first_name": "Eve", "last_name": "Emp"},
        role_codes=[RoleCode.EMPLOYEE],
        actor=admin_user,
    )

    analyst_client = APIClient()
    analyst_client.credentials(HTTP_AUTHORIZATION=f"Bearer {issue_jwt_tokens(analyst)['access']}")

    emp_client = APIClient()
    emp_client.credentials(HTTP_AUTHORIZATION=f"Bearer {issue_jwt_tokens(employee)['access']}")

    # Employee cannot access deep analytics/reports, Analyst can
    assert emp_client.get(reverse("analytics-revenue-margins")).status_code == status.HTTP_403_FORBIDDEN
    assert emp_client.get(reverse("report-export"), {"report_type": "sales"}).status_code == status.HTTP_403_FORBIDDEN

    # Dashboard Summary
    dash_resp = analyst_client.get(reverse("dashboard-summary"))
    assert dash_resp.status_code == status.HTTP_200_OK
    dash = dash_resp.json()["data"]
    assert dash["total_revenue"] == 2200.0
    assert dash["total_orders"] == 3
    assert dash["total_customers"] == 2
    assert dash["total_products"] == 2
    assert len(dash["inventory_alerts"]) == 1  # Ergo Mouse (stock 6 <= 15)

    # Revenue & Margin Verification: Total Rev = 2200, COGS = 600 + 640 + 40 = 1280, Profit = 920
    margin_resp = analyst_client.get(reverse("analytics-revenue-margins"))
    assert margin_resp.status_code == status.HTTP_200_OK
    totals = margin_resp.json()["data"]["totals"]
    assert totals["gross_revenue"] == 2200.0
    assert totals["cogs"] == 1280.0
    assert totals["gross_profit"] == 920.0

    # Category & Product performance
    cat_resp = analyst_client.get(reverse("analytics-categories"))
    assert cat_resp.status_code == status.HTTP_200_OK
    assert cat_resp.json()["data"][0]["category_name"] == "Electronics"

    prod_resp = analyst_client.get(reverse("analytics-products"))
    assert prod_resp.status_code == status.HTTP_200_OK
    assert prod_resp.json()["data"][0]["sku"] == "LAP-01"

    # Customer buying patterns (1 repeat buyer out of 2 active = 50%)
    cust_resp = analyst_client.get(reverse("analytics-customers"))
    assert cust_resp.status_code == status.HTTP_200_OK
    cust_data = cust_resp.json()["data"]
    assert cust_data["active_buyers_in_period"] == 2
    assert cust_data["repeat_buyers_in_period"] == 1
    assert cust_data["repeat_buyer_rate_pct"] == 50.0

    # Report exports (CSV, XLSX, PDF)
    csv_resp = analyst_client.get(reverse("report-export"), {"report_type": "sales", "export_format": "csv"})
    assert csv_resp.status_code == status.HTTP_200_OK
    assert "text/csv" in csv_resp["Content-Type"]
    assert b"Order #" in csv_resp.content

    xlsx_resp = analyst_client.get(reverse("report-export"), {"report_type": "inventory", "export_format": "xlsx"})
    assert xlsx_resp.status_code == status.HTTP_200_OK
    assert "spreadsheetml" in xlsx_resp["Content-Type"]
    assert xlsx_resp.content.startswith(b"PK")  # ZIP/XLSX magic bytes

    pdf_resp = analyst_client.get(reverse("report-export"), {"report_type": "revenue", "export_format": "pdf"})
    assert pdf_resp.status_code == status.HTTP_200_OK
    assert pdf_resp["Content-Type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF")
