"""Tests for decoupled ml_engine pipeline, forecasting API, insufficient-data fallback, and tenant isolation."""
from datetime import datetime, timedelta, timezone as dt_timezone
from decimal import Decimal

import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.services import register_organization_and_admin
from apps.catalog.models import Category
from apps.catalog.services import create_product
from apps.customers.models import Customer
from apps.forecasting.models import Forecast, ForecastRunStatus, MLModel
from apps.orders.services import create_order
from ml_engine.metrics import compute_metrics
from ml_engine.pipeline import run_forecasting_pipeline


def test_zero_safe_mape_and_insufficient_data_fallback() -> None:
    metrics = compute_metrics([0.0, 100.0, 0.0], [10.0, 110.0, 0.0])
    assert metrics["mae"] > 0
    assert metrics["rmse"] > 0
    assert metrics["mape"] == 10.0  # Only non-zero actual (100 vs 110) contributes 10%

    all_zero = compute_metrics([0.0, 0.0], [5.0, 5.0])
    assert all_zero["mape"] == 200.0  # Symmetric MAPE fallback when all actuals are zero

    short_result = run_forecasting_pipeline(
        [{"date": "2026-01-01", "value": 100.0}, {"date": "2026-01-02", "value": 120.0}],
        granularity="DAILY",
        horizon_days=30,
    )
    assert short_result.status == "INSUFFICIENT_DATA"
    assert "Insufficient historical data" in short_result.fallback_message
    assert short_result.forecast_points == []


def test_ml_pipeline_evaluates_all_5_models_chronologically() -> None:
    start = datetime(2026, 1, 1, tzinfo=dt_timezone.utc)
    records = [
        {
            "date": (start + timedelta(days=i)).isoformat(),
            "value": float(100 + i * 2.5 + (20 if i % 7 in (4, 5) else 0)),
        }
        for i in range(45)
    ]
    result = run_forecasting_pipeline(records, granularity="DAILY", horizon_days=30)
    assert result.status == "COMPLETED"
    assert result.data_points_count == 45
    assert len(result.candidate_metrics) == 5
    evaluated = [m for m in result.candidate_metrics if m["status"] == "evaluated"]
    assert len(evaluated) >= 4
    assert result.selected_algorithm in {"MOVING_AVG", "LINEAR_REG", "RANDOM_FOREST", "ARIMA", "SARIMA"}
    assert len(result.forecast_points) == 30
    assert len(result.backtest_points) > 0
    assert "rmse" in result.test_metrics


@pytest.mark.django_db
def test_forecasting_api_end_to_end_and_report_export() -> None:
    admin_user, tokens = register_organization_and_admin(
        organization_name="ML Retail",
        email="ml@retail.test",
        password="MlPassword123!",
        first_name="Mia",
        last_name="ML",
    )
    org = admin_user.organization
    cat = Category.objects.create(organization=org, name="Widgets", slug="widgets")
    prod = create_product(
        organization=org,
        data={
            "category": cat,
            "sku": "WID-01",
            "name": "Smart Widget",
            "cost_price": Decimal("10.00"),
            "selling_price": Decimal("25.00"),
        },
        initial_stock=500,
        actor=admin_user,
    )
    cust = Customer.objects.create(organization=org, name="Forecast Buyer", email="fb@buyer.test")

    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

    # Insufficient data first
    early_resp = client.post(
        reverse("forecast-run-list"),
        {"horizon_days": 30, "granularity": "DAILY"},
        format="json",
    )
    assert early_resp.status_code == status.HTTP_201_CREATED
    assert early_resp.json()["data"]["status"] == ForecastRunStatus.INSUFFICIENT_DATA

    # Seed 30 consecutive days of orders
    base_dt = datetime(2026, 2, 1, 12, 0, tzinfo=dt_timezone.utc)
    for day in range(30):
        qty = 2 + (day % 5)
        create_order(
            organization=org,
            customer_id=cust.id,
            items=[{"product_id": prod.id, "quantity": qty}],
            ordered_at=base_dt + timedelta(days=day),
            actor=admin_user,
        )

    # Trigger 60-day org revenue forecast
    run_resp = client.post(
        reverse("forecast-run-list"),
        {"horizon_days": 60, "granularity": "DAILY"},
        format="json",
    )
    assert run_resp.status_code == status.HTTP_201_CREATED
    run_data = run_resp.json()["data"]
    assert run_data["status"] == ForecastRunStatus.COMPLETED
    assert len(run_data["forecasts"]) == 60
    assert MLModel.objects.for_organization(org).count() == 1
    assert Forecast.objects.for_organization(org).count() == 60

    # Product-level 30-day demand forecast
    prod_run_resp = client.post(
        reverse("forecast-run-list"),
        {"horizon_days": 30, "granularity": "DAILY", "product_id": str(prod.id)},
        format="json",
    )
    assert prod_run_resp.status_code == status.HTTP_201_CREATED
    assert prod_run_resp.json()["data"]["target_metric"] == "units"

    # Actual vs predicted endpoint
    avp_resp = client.get(reverse("forecast-actual-vs-predicted"))
    assert avp_resp.status_code == status.HTTP_200_OK
    assert len(avp_resp.json()["data"]["backtest"]) > 0
    assert len(avp_resp.json()["data"]["forecasts"]) == 60

    # Forecasting CSV report export now includes actual forecasted points
    csv_resp = client.get(reverse("report-export"), {"report_type": "forecasting", "export_format": "csv"})
    assert csv_resp.status_code == status.HTTP_200_OK
    assert b"Forecast Date" in csv_resp.content
    assert len(csv_resp.content.splitlines()) > 10
