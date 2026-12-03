"""Idempotent demo dataset seeder for local development & portfolio demonstrations.

Usage (from backend/ directory with .venv active):
    python ../scripts/seed_demo_data.py
"""
from datetime import timedelta
from decimal import Decimal
import os
from pathlib import Path
import random
import sys

_SCRIPT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = _SCRIPT_ROOT / "backend" if (_SCRIPT_ROOT / "backend" / "manage.py").exists() else _SCRIPT_ROOT
sys.path.insert(0, str(BACKEND_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

import django  # noqa: E402

django.setup()

from django.utils import timezone  # noqa: E402
from apps.accounts.models import RoleCode, User  # noqa: E402
from apps.accounts.services import create_org_user, register_organization_and_admin  # noqa: E402
from apps.catalog.services import create_category, create_product  # noqa: E402
from apps.customers.services import create_customer  # noqa: E402
from apps.forecasting.services import trigger_forecast_run  # noqa: E402
from apps.orders.models import PaymentMethod  # noqa: E402
from apps.orders.services import create_order, record_payment  # noqa: E402
from apps.suppliers.services import create_purchase_record, create_supplier  # noqa: E402


def run_seed() -> None:
    demo_email = os.environ.get("DEMO_ADMIN_EMAIL", "admin@northstar-demo.local")
    demo_password = os.environ.get("DEMO_ADMIN_PASSWORD", "DemoAdminPass123!")

    if User.objects.filter(email=demo_email).exists():
        print(f"Demo dataset already exists for {demo_email}. Skipping.")
        return

    print("Seeding Northstar Retail Demo Organization...")
    admin_user, _ = register_organization_and_admin(
        organization_name="Northstar Retail Group",
        email=demo_email,
        password=demo_password,
        first_name="Nora",
        last_name="Sterling",
        currency="USD",
    )
    org = admin_user.organization

    create_org_user(
        organization=org,
        data={
            "email": "analyst@northstar-demo.local",
            "password": demo_password,
            "first_name": "Alan",
            "last_name": "Vance",
            "job_title": "Lead BI Analyst",
        },
        role_codes=[RoleCode.BUSINESS_ANALYST],
        actor=admin_user,
    )

    cat_elec = create_category(organization=org, data={"name": "Electronics"}, actor=admin_user)
    cat_office = create_category(organization=org, data={"name": "Office Furniture"}, actor=admin_user)
    cat_acc = create_category(organization=org, data={"name": "Accessories"}, actor=admin_user)

    catalog_specs = [
        (cat_elec, "NS-LAP-01", "ProBook 15 Laptop", "680.00", "1150.00", 120),
        (cat_elec, "NS-MON-02", "UltraWide 34 Monitor", "290.00", "520.00", 100),
        (cat_office, "NS-CHR-03", "ErgoFlex Task Chair", "140.00", "299.00", 150),
        (cat_office, "NS-DSK-04", "Apex Standing Desk", "260.00", "549.00", 90),
        (cat_acc, "NS-KEY-05", "MechPro Keyboard", "45.00", "119.00", 250),
        (cat_acc, "NS-MOU-06", "Precision Wireless Mouse", "22.00", "59.00", 300),
    ]
    products = [
        create_product(
            organization=org,
            data={
                "category": cat,
                "sku": sku,
                "name": name,
                "cost_price": Decimal(cost),
                "selling_price": Decimal(price),
                "reorder_level": 15,
            },
            initial_stock=stock,
            actor=admin_user,
        )
        for cat, sku, name, cost, price, stock in catalog_specs
    ]

    supplier = create_supplier(
        organization=org,
        data={"name": "Pacific Tech Wholesale", "email": "orders@pacifictech.local", "lead_time_days": 4},
        actor=admin_user,
    )
    create_purchase_record(
        organization=org,
        supplier=supplier,
        product=products[0],
        quantity=20,
        unit_cost=Decimal("670.00"),
        reference_no="PO-DEMO-001",
        actor=admin_user,
    )

    customers = [
        create_customer(
            organization=org,
            data={"name": f"Client {idx + 1}", "email": f"client{idx + 1}@demo-buyers.local", "company_name": f"Enterprise {idx + 1} LLC"},
            actor=admin_user,
        )
        for idx in range(8)
    ]

    rng = random.Random(42)
    now = timezone.now()
    for day_offset in range(59, -1, -1):
        order_dt = now - timedelta(days=day_offset)
        daily_orders = 2 if order_dt.weekday() in (4, 5) else 1
        for _ in range(daily_orders):
            chosen_products = rng.sample(products, k=rng.randint(1, 2))
            items = [{"product_id": p.id, "quantity": rng.randint(1, 2)} for p in chosen_products]
            order = create_order(
                organization=org,
                customer_id=rng.choice(customers).id,
                items=items,
                tax_rate=Decimal("8.00"),
                ordered_at=order_dt,
                actor=admin_user,
            )
            record_payment(
                order=order,
                amount=order.total_amount,
                method=PaymentMethod.CARD,
                actor=admin_user,
            )

    run = trigger_forecast_run(organization=org, actor=admin_user, horizon_days=30, granularity="DAILY")
    print(f"Seed complete! Admin: {demo_email} | Forecast Run: {run.status} ({run.selected_model})")


if __name__ == "__main__":
    run_seed()
