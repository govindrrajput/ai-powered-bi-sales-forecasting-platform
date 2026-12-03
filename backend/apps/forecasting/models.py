"""MLModel, ForecastRun, and Forecast persistence models."""
from django.conf import settings
from django.db import models
from django.utils import timezone

from common.models import OrganizationScopedModel


class AlgorithmType(models.TextChoices):
    """Supported forecasting algorithms."""

    MOVING_AVG = "MOVING_AVG", "Moving Average Baseline"
    LINEAR_REG = "LINEAR_REG", "Linear Regression"
    RANDOM_FOREST = "RANDOM_FOREST", "Random Forest"
    ARIMA = "ARIMA", "ARIMA"
    SARIMA = "SARIMA", "SARIMA"


class ForecastGranularity(models.TextChoices):
    """Time-series aggregation granularity."""

    DAILY = "DAILY", "Daily"
    MONTHLY = "MONTHLY", "Monthly"


class ForecastRunStatus(models.TextChoices):
    """Execution lifecycle status for a forecasting run."""

    PENDING = "PENDING", "Pending"
    RUNNING = "RUNNING", "Running"
    COMPLETED = "COMPLETED", "Completed"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA", "Insufficient Data"
    FAILED = "FAILED", "Failed"


class MLModel(OrganizationScopedModel):
    """Metadata registry for trained forecasting models."""

    name = models.CharField(max_length=120)
    algorithm = models.CharField(max_length=32, choices=AlgorithmType.choices, db_index=True)
    version = models.PositiveIntegerField(default=1)
    hyperparameters = models.JSONField(default=dict, blank=True)
    features = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True)
    trained_at = models.DateTimeField(default=timezone.now)

    class Meta(OrganizationScopedModel.Meta):
        db_table = "ml_models"
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "algorithm", "version"],
                name="uniq_ml_model_org_algo_version",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} v{self.version}"


class ForecastRun(OrganizationScopedModel):
    """Tracks execution, model evaluation metrics, EDA, and backtesting for a forecast job."""

    triggered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="forecast_runs",
    )
    selected_model = models.ForeignKey(
        MLModel,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="forecast_runs",
    )
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="forecast_runs",
    )
    granularity = models.CharField(
        max_length=16,
        choices=ForecastGranularity.choices,
        default=ForecastGranularity.DAILY,
    )
    horizon_days = models.PositiveIntegerField(default=30)
    target_metric = models.CharField(max_length=20, default="revenue")
    status = models.CharField(
        max_length=24,
        choices=ForecastRunStatus.choices,
        default=ForecastRunStatus.PENDING,
        db_index=True,
    )
    mae = models.FloatField(null=True, blank=True)
    rmse = models.FloatField(null=True, blank=True)
    mape = models.FloatField(null=True, blank=True)
    all_model_metrics = models.JSONField(default=list, blank=True)
    eda_summary = models.JSONField(default=dict, blank=True)
    backtest_results = models.JSONField(default=list, blank=True)
    data_points_count = models.PositiveIntegerField(default=0)
    fallback_message = models.TextField(blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta(OrganizationScopedModel.Meta):
        db_table = "forecast_runs"
        indexes = [
            models.Index(fields=["organization", "status", "completed_at"]),
        ]

    def __str__(self) -> str:
        scope = self.product.sku if self.product else "ORG_SALES"
        return f"Run {self.id} [{scope}] ({self.status})"


class Forecast(OrganizationScopedModel):
    """Individual future prediction point produced by a ForecastRun."""

    forecast_run = models.ForeignKey(ForecastRun, on_delete=models.CASCADE, related_name="forecasts")
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="forecasts",
    )
    forecast_date = models.DateField(db_index=True)
    predicted_value = models.DecimalField(max_digits=14, decimal_places=2)
    lower_bound = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    upper_bound = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    actual_value = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)

    class Meta(OrganizationScopedModel.Meta):
        db_table = "forecasts"
        ordering = ["forecast_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["forecast_run", "product", "forecast_date"],
                name="uniq_forecast_run_product_date",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "forecast_date"]),
        ]

    def __str__(self) -> str:
        return f"{self.forecast_date}: {self.predicted_value}"
