"""Cross-module end-to-end integration and security tests."""
from datetime import datetime, timedelta, timezone as dt_timezone
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.services import register_organization_and_admin
from apps.audit.models import AuditLog
from apps.catalog.models import Category
from apps.catalog.services import create_product
from apps.customers.models import Customer
from apps.orders.services import create_order
from common.validators import validate_image_upload


@pytest.mark.django_db
def test_auth_rate_limiting_enforced() -> None:
    client = APIClient()
    # Auth throttle rate is configured at 10/minute in base.py
    statuses = []
    for _ in range(11):
        resp = client.post(
            reverse("auth-login"),
            {"email": "nonexistent@test.local", "password": "BadPassword123!"},
            format="json",
        )
        statuses.append(resp.status_code)

    assert statuses[:10] == [status.HTTP_401_UNAUTHORIZED] * 10
    assert statuses[10] == status.HTTP_429_TOO_MANY_REQUESTS


def test_file_upload_validator_blocks_unsafe_extensions_and_oversized_files() -> None:
    good_file = SimpleUploadedFile("logo.png", b"png-bytes", content_type="image/png")
    validate_image_upload(good_file)

    bad_ext = SimpleUploadedFile("malware.exe", b"MZ", content_type="application/octet-stream")
    with pytest.raises(DjangoValidationError):
        validate_image_upload(bad_ext)

    oversized = SimpleUploadedFile("huge.jpg", b"x" * (5 * 1024 * 1024 + 1), content_type="image/jpeg")
    with pytest.raises(DjangoValidationError):
        validate_image_upload(oversized)


@pytest.mark.django_db(transaction=True)
def test_full_end_to_end_business_workflow() -> None:
    admin_user, tokens = register_organization_and_admin(
        organization_name="Summit SaaS Demo",
        email="founder@summit.test",
        password="SummitPassword123!",
        first_name="Sam",
        last_name="Founder",
    )
    org = admin_user.organization
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

    cat = Category.objects.create(organization=org, name="Equipment", slug="equipment")
    prod = create_product(
        organization=org,
        data={
            "category": cat,
            "sku": "SUM-01",
            "name": "Telemetry Unit",
            "cost_price": Decimal("40.00"),
            "selling_price": Decimal("100.00"),
            "reorder_level": 5,
        },
        initial_stock=200,
        actor=admin_user,
    )
    cust = Customer.objects.create(organization=org, name="Enterprise Client", email="client@ent.test")

    base_dt = datetime(2026, 3, 1, 10, 0, tzinfo=dt_timezone.utc)
    for i in range(25):
        create_order(
            organization=org,
            customer_id=cust.id,
            items=[{"product_id": prod.id, "quantity": 1 + (i % 3)}],
            ordered_at=base_dt + timedelta(days=i),
            actor=admin_user,
        )

    # Dashboard, Analytics, Forecasting, Reports, Audit Logs, Notifications all succeed cohesively
    assert client.get(reverse("dashboard-summary")).status_code == status.HTTP_200_OK
    margin_resp = client.get(
        reverse("analytics-revenue-margins"),
        {"start_date": "2026-03-01", "end_date": "2026-03-31"},
    )
    assert margin_resp.json()["data"]["totals"]["profit_margin_pct"] == 60.0

    fc_resp = client.post(reverse("forecast-run-list"), {"horizon_days": 30, "granularity": "DAILY"}, format="json")
    assert fc_resp.status_code == status.HTTP_201_CREATED
    assert fc_resp.json()["data"]["status"] == "COMPLETED"

    rep_resp = client.get(reverse("report-export"), {"report_type": "forecasting", "export_format": "pdf"})
    assert rep_resp.status_code == status.HTTP_200_OK
    assert rep_resp.content.startswith(b"%PDF")

    assert AuditLog.objects.filter(organization=org, action="FORECAST_RUN_COMPLETED").exists()
    assert client.get(reverse("notification-list")).status_code == status.HTTP_200_OK
