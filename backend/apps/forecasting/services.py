"""Service layer connecting PostgreSQL sales history to ml_engine forecasting pipeline."""
from decimal import ROUND_HALF_UP, Decimal
import logging
from typing import Any

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.audit.services import record_audit_log
from apps.catalog.models import Product
from apps.forecasting.models import Forecast, ForecastGranularity, ForecastRun, ForecastRunStatus, MLModel
from apps.orders.models import Order, OrderItem, OrderStatus
from common.exceptions import BusinessLogicError, TenantIsolationError

logger = logging.getLogger(__name__)


def _to_decimal(val: float | None) -> Decimal | None:
    if val is None:
        return None
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def extract_historical_sales_records(*, organization_id, product_id=None) -> list[dict[str, Any]]:
    """Extract non-cancelled historical sales records from PostgreSQL."""
    if product_id is not None:
        rows = (
            OrderItem.objects.filter(
                order__organization_id=organization_id,
                product_id=product_id,
            )
            .exclude(order__status=OrderStatus.CANCELLED)
            .values("order__ordered_at", "quantity")
        )
        return [{"date": r["order__ordered_at"], "value": float(r["quantity"])} for r in rows]

    rows = (
        Order.objects.for_organization(organization_id)
        .exclude(status=OrderStatus.CANCELLED)
        .values("ordered_at", "total_amount")
    )
    return [{"date": r["ordered_at"], "value": float(r["total_amount"])} for r in rows]


def execute_forecast_run(run_id: str) -> ForecastRun:
    """Execute the full ML forecasting pipeline for a persisted ForecastRun."""
    run = ForecastRun.objects.select_related("organization", "product", "triggered_by").get(id=run_id)
    run.status = ForecastRunStatus.RUNNING
    run.started_at = timezone.now()
    run.save(update_fields=["status", "started_at", "updated_at"])

    try:
        from ml_engine.pipeline import run_forecasting_pipeline

        records = extract_historical_sales_records(
            organization_id=run.organization_id,
            product_id=run.product_id,
        )
        result = run_forecasting_pipeline(
            records,
            granularity=run.granularity,
            horizon_days=run.horizon_days,
        )

        with transaction.atomic():
            run.data_points_count = result.data_points_count
            run.eda_summary = result.eda_summary
            run.all_model_metrics = result.candidate_metrics
            run.backtest_results = result.backtest_points
            run.completed_at = timezone.now()

            if result.status == "INSUFFICIENT_DATA":
                run.status = ForecastRunStatus.INSUFFICIENT_DATA
                run.fallback_message = result.fallback_message
                run.save()
                return run

            max_ver = (
                MLModel.objects.for_organization(run.organization_id)
                .filter(algorithm=result.selected_algorithm)
                .aggregate(m=Max("version"))["m"]
                or 0
            )
            ml_model = MLModel.objects.create(
                organization=run.organization,
                name=result.selected_model_name,
                algorithm=result.selected_algorithm,
                version=max_ver + 1,
                hyperparameters=result.selected_hyperparameters,
                features=result.selected_features,
                is_active=True,
                trained_at=timezone.now(),
            )

            run.selected_model = ml_model
            run.mae = result.test_metrics.get("mae")
            run.rmse = result.test_metrics.get("rmse")
            run.mape = result.test_metrics.get("mape")
            run.status = ForecastRunStatus.COMPLETED
            run.fallback_message = ""
            run.save()

            forecast_objs = [
                Forecast(
                    organization=run.organization,
                    forecast_run=run,
                    product=run.product,
                    forecast_date=pt["date"],
                    predicted_value=_to_decimal(pt["predicted_value"]),
                    lower_bound=_to_decimal(pt["lower_bound"]),
                    upper_bound=_to_decimal(pt["upper_bound"]),
                )
                for pt in result.forecast_points
            ]
            Forecast.objects.bulk_create(forecast_objs)

            record_audit_log(
                action="FORECAST_RUN_COMPLETED",
                resource_type="ForecastRun",
                resource_id=str(run.id),
                organization=run.organization,
                actor=run.triggered_by,
                changes={
                    "algorithm": result.selected_algorithm,
                    "horizon_days": run.horizon_days,
                    "rmse": run.rmse,
                },
            )
        return run
    except Exception as exc:
        logger.exception("Forecast run %s failed", run_id, exc_info=exc)
        run.status = ForecastRunStatus.FAILED
        run.fallback_message = f"Forecasting execution error: {exc}"
        run.completed_at = timezone.now()
        run.save(update_fields=["status", "fallback_message", "completed_at", "updated_at"])
        return run


def trigger_forecast_run(
    *,
    organization,
    actor,
    horizon_days: int = 30,
    granularity: str = ForecastGranularity.DAILY,
    product_id=None,
    request=None,
) -> ForecastRun:
    """Create a ForecastRun and enqueue execution via Celery."""
    from apps.forecasting.tasks import run_forecast_task

    if horizon_days not in {30, 60, 90}:
        raise BusinessLogicError("Horizon must be 30, 60, or 90 days.")

    product = None
    if product_id is not None:
        try:
            product = Product.objects.get(id=product_id)
        except Product.DoesNotExist as exc:
            raise BusinessLogicError("Selected product does not exist.") from exc
        if product.organization_id != organization.id:
            raise TenantIsolationError("Product does not belong to your organization.")

    run = ForecastRun.objects.create(
        organization=organization,
        triggered_by=actor if getattr(actor, "is_authenticated", False) else None,
        product=product,
        granularity=granularity,
        horizon_days=horizon_days,
        target_metric="units" if product else "revenue",
        status=ForecastRunStatus.PENDING,
    )

    run_forecast_task.delay(str(run.id))
    run.refresh_from_db()
    return run
