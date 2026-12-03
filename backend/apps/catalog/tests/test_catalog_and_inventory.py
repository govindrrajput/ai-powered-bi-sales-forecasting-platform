"""Tests for catalog CRUD, inventory ledger, valuation, alerts, and constraints."""
from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleCode
from apps.accounts.services import create_org_user, issue_jwt_tokens, register_organization_and_admin
from apps.catalog.models import Category, Product
from apps.inventory.models import MovementType, StockMovement


@pytest.mark.django_db
def test_product_catalog_inventory_and_valuation_flow() -> None:
    admin_user, tokens = register_organization_and_admin(
        organization_name="Apex Goods",
        email="apex@admin.test",
        password="ApexPassword123!",
        first_name="Alex",
        last_name="Admin",
    )
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

    # Create category
    cat_resp = client.post(reverse("category-list"), {"name": "Electronics"}, format="json")
    assert cat_resp.status_code == status.HTTP_201_CREATED
    cat_id = cat_resp.json()["data"]["id"]

    # Create product with initial stock
    prod_resp = client.post(
        reverse("product-list"),
        {
            "category": cat_id,
            "sku": "sku-100",
            "name": "Wireless Scanner",
            "cost_price": "50.00",
            "selling_price": "95.00",
            "reorder_level": 15,
            "initial_stock": 20,
        },
        format="json",
    )
    assert prod_resp.status_code == status.HTTP_201_CREATED
    prod_data = prod_resp.json()["data"]
    assert prod_data["sku"] == "SKU-100"
    assert prod_data["quantity_on_hand"] == 20
    prod_id = prod_data["id"]

    # Duplicate SKU in same org rejected
    dup_resp = client.post(
        reverse("product-list"),
        {
            "category": cat_id,
            "sku": "SKU-100",
            "name": "Duplicate Scanner",
            "cost_price": "10.00",
            "selling_price": "20.00",
        },
        format="json",
    )
    assert dup_resp.status_code == status.HTTP_400_BAD_REQUEST

    # Stock adjustment OUT triggering low stock alert
    adj_resp = client.post(
        reverse("inventory-adjust"),
        {
            "product_id": prod_id,
            "movement_type": MovementType.OUT,
            "quantity": 10,
            "reason": "Damaged batch",
        },
        format="json",
    )
    assert adj_resp.status_code == status.HTTP_200_OK
    assert adj_resp.json()["data"]["quantity_on_hand"] == 10
    assert adj_resp.json()["data"]["is_low_stock"] is True

    # Insufficient stock rejected with 409 Conflict
    over_out = client.post(
        reverse("inventory-adjust"),
        {
            "product_id": prod_id,
            "movement_type": MovementType.OUT,
            "quantity": 50,
            "reason": "Too much",
        },
        format="json",
    )
    assert over_out.status_code == status.HTTP_409_CONFLICT

    # Valuation check: 10 units * 50.00 cost = 500.00; 10 * 95.00 retail = 950.00
    val_resp = client.get(reverse("inventory-valuation"))
    assert val_resp.status_code == status.HTTP_200_OK
    val_data = val_resp.json()["data"]
    assert val_data["total_skus"] == 1
    assert val_data["total_units"] == 10
    assert val_data["total_cost_value"] == "500.00"
    assert val_data["total_retail_value"] == "950.00"
    assert val_data["low_stock_count"] == 1

    # Low-stock alerts endpoint
    alerts_resp = client.get(reverse("inventory-alerts"))
    assert alerts_resp.status_code == status.HTTP_200_OK
    assert len(alerts_resp.json()["data"]) == 1

    # Movement history recorded 2 entries (initial IN + manual OUT)
    assert StockMovement.objects.for_organization(admin_user.organization).count() == 2


@pytest.mark.django_db
def test_product_db_negative_price_constraint_and_analyst_readonly() -> None:
    admin_user, _ = register_organization_and_admin(
        organization_name="Constraint Org",
        email="const@org.test",
        password="StrongPassword123!",
        first_name="Con",
        last_name="Admin",
    )
    cat = Category.objects.create(organization=admin_user.organization, name="Hardware", slug="hardware")

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Product.objects.create(
                organization=admin_user.organization,
                category=cat,
                sku="NEG-1",
                name="Bad Product",
                cost_price=Decimal("-5.00"),
                selling_price=Decimal("10.00"),
            )

    analyst = create_org_user(
        organization=admin_user.organization,
        data={
            "email": "analyst@org.test",
            "password": "AnalystPassword123!",
            "first_name": "Ana",
            "last_name": "Lyst",
        },
        role_codes=[RoleCode.BUSINESS_ANALYST],
        actor=admin_user,
    )
    analyst_client = APIClient()
    analyst_client.credentials(HTTP_AUTHORIZATION=f"Bearer {issue_jwt_tokens(analyst)['access']}")

    assert analyst_client.get(reverse("product-list")).status_code == status.HTTP_200_OK
    assert (
        analyst_client.post(
            reverse("category-list"),
            {"name": "Forbidden Cat"},
            format="json",
        ).status_code
        == status.HTTP_403_FORBIDDEN
    )
