"""End-to-end chronological ML training, evaluation, selection, and forecasting pipeline."""
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from ml_engine.eda import analyze_time_series
from ml_engine.metrics import compute_metrics
from ml_engine.models.arima_model import ARIMAForecaster
from ml_engine.models.base import BaseForecaster
from ml_engine.models.linear_regression import LinearRegressionForecaster
from ml_engine.models.moving_average import MovingAverageForecaster
from ml_engine.models.random_forest import RandomForestForecaster
from ml_engine.models.sarima_model import SARIMAForecaster
from ml_engine.preprocessing import prepare_sales_series
from ml_engine.splitters import chronological_split

MIN_DAILY_PERIODS = 14
MIN_MONTHLY_PERIODS = 6


@dataclass
class ForecastPipelineResult:
    """Complete output of an ML forecasting run."""

    status: str  # "COMPLETED" or "INSUFFICIENT_DATA"
    granularity: str
    horizon_days: int
    data_points_count: int
    eda_summary: dict[str, Any] = field(default_factory=dict)
    selected_algorithm: str = ""
    selected_model_name: str = ""
    selected_hyperparameters: dict[str, Any] = field(default_factory=dict)
    selected_features: list[str] = field(default_factory=list)
    test_metrics: dict[str, float] = field(default_factory=dict)
    candidate_metrics: list[dict[str, Any]] = field(default_factory=list)
    backtest_points: list[dict[str, Any]] = field(default_factory=list)
    forecast_points: list[dict[str, Any]] = field(default_factory=list)
    fallback_message: str = ""


def _build_candidates(granularity: str) -> list[BaseForecaster]:
    return [
        MovingAverageForecaster(granularity=granularity),
        LinearRegressionForecaster(granularity=granularity),
        RandomForestForecaster(granularity=granularity),
        ARIMAForecaster(granularity=granularity),
        SARIMAForecaster(granularity=granularity),
    ]


def _instantiate_by_code(code: str, granularity: str) -> BaseForecaster:
    mapping = {
        "MOVING_AVG": lambda: MovingAverageForecaster(granularity=granularity),
        "LINEAR_REG": lambda: LinearRegressionForecaster(granularity=granularity),
        "RANDOM_FOREST": lambda: RandomForestForecaster(granularity=granularity),
        "ARIMA": lambda: ARIMAForecaster(granularity=granularity),
        "SARIMA": lambda: SARIMAForecaster(granularity=granularity),
    }
    return mapping[code]()


def run_forecasting_pipeline(
    records: list[dict[str, Any]],
    *,
    granularity: str = "DAILY",
    horizon_days: int = 30,
) -> ForecastPipelineResult:
    """Execute preprocessing, EDA, chronological validation/test, model selection, and forecasting."""
    prepared = prepare_sales_series(records, granularity=granularity)
    eda_summary = analyze_time_series(prepared.series, granularity=granularity)
    min_required = MIN_MONTHLY_PERIODS if granularity == "MONTHLY" else MIN_DAILY_PERIODS

    if prepared.total_periods < min_required:
        return ForecastPipelineResult(
            status="INSUFFICIENT_DATA",
            granularity=granularity,
            horizon_days=horizon_days,
            data_points_count=prepared.total_periods,
            eda_summary=eda_summary,
            fallback_message=(
                f"Insufficient historical data for {granularity.lower()} forecasting: "
                f"found {prepared.total_periods} period(s), minimum {min_required} required."
            ),
        )

    split = chronological_split(prepared.series)
    candidates = _build_candidates(granularity)
    candidate_metrics: list[dict[str, Any]] = []
    valid_candidates: list[tuple[float, float, BaseForecaster]] = []

    val_steps = len(split.validation)
    val_actual = split.validation.to_numpy(dtype=float)

    for model in candidates:
        try:
            model.fit(split.train)
            val_out = model.predict(steps=val_steps, start_after=split.train.index[-1])
            metrics = compute_metrics(val_actual, val_out.predicted)
            candidate_metrics.append(
                {
                    "algorithm": model.algorithm_code,
                    "display_name": model.display_name,
                    "status": "evaluated",
                    "validation_mae": metrics["mae"],
                    "validation_rmse": metrics["rmse"],
                    "validation_mape": metrics["mape"],
                }
            )
            valid_candidates.append((metrics["rmse"], metrics["mae"], model))
        except Exception as exc:
            candidate_metrics.append(
                {
                    "algorithm": model.algorithm_code,
                    "display_name": model.display_name,
                    "status": "skipped",
                    "reason": str(exc),
                }
            )

    if not valid_candidates:
        return ForecastPipelineResult(
            status="INSUFFICIENT_DATA",
            granularity=granularity,
            horizon_days=horizon_days,
            data_points_count=prepared.total_periods,
            eda_summary=eda_summary,
            candidate_metrics=candidate_metrics,
            fallback_message="No forecasting model could be fit on the current historical series.",
        )

    valid_candidates.sort(key=lambda item: (item[0], item[1]))
    best_code = valid_candidates[0][2].algorithm_code

    # Evaluate the selected model on the unseen holdout test set (trained on train + validation)
    train_val = pd.concat([split.train, split.validation])
    test_model = _instantiate_by_code(best_code, granularity)
    test_model.fit(train_val)
    test_out = test_model.predict(steps=len(split.test), start_after=train_val.index[-1])
    test_actual = split.test.to_numpy(dtype=float)
    test_metrics = compute_metrics(test_actual, test_out.predicted)

    backtest_points = [
        {
            "date": dt.date().isoformat(),
            "actual_value": round(float(actual), 2),
            "predicted_value": round(float(pred), 2),
            "lower_bound": round(float(lo), 2),
            "upper_bound": round(float(hi), 2),
        }
        for dt, actual, pred, lo, hi in zip(
            split.test.index,
            test_actual,
            test_out.predicted,
            test_out.lower_bound,
            test_out.upper_bound,
        )
    ]

    # Refit selected model on all available historical data to predict future horizon
    final_model = _instantiate_by_code(best_code, granularity)
    final_model.fit(prepared.series)
    forecast_steps = max(1, round(horizon_days / 30)) if granularity == "MONTHLY" else horizon_days
    future_out = final_model.predict(steps=forecast_steps, start_after=prepared.series.index[-1])

    forecast_points = [
        {
            "date": dt.date().isoformat(),
            "predicted_value": round(float(pred), 2),
            "lower_bound": round(float(lo), 2),
            "upper_bound": round(float(hi), 2),
        }
        for dt, pred, lo, hi in zip(
            future_out.dates,
            future_out.predicted,
            future_out.lower_bound,
            future_out.upper_bound,
        )
    ]

    return ForecastPipelineResult(
        status="COMPLETED",
        granularity=granularity,
        horizon_days=horizon_days,
        data_points_count=prepared.total_periods,
        eda_summary=eda_summary,
        selected_algorithm=final_model.algorithm_code,
        selected_model_name=final_model.display_name,
        selected_hyperparameters=final_model.hyperparameters,
        selected_features=final_model.features_used,
        test_metrics=test_metrics,
        candidate_metrics=candidate_metrics,
        backtest_points=backtest_points,
        forecast_points=forecast_points,
    )
