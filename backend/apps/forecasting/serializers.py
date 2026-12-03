"""Serializers for MLModel, ForecastRun, and Forecast endpoints."""
from rest_framework import serializers

from apps.forecasting.models import Forecast, ForecastGranularity, ForecastRun, MLModel


class MLModelSerializer(serializers.ModelSerializer):
    """Trained ML model registry representation."""

    class Meta:
        model = MLModel
        fields = [
            "id",
            "name",
            "algorithm",
            "version",
            "hyperparameters",
            "features",
            "is_active",
            "trained_at",
        ]


class ForecastSerializer(serializers.ModelSerializer):
    """Individual forecasted period prediction."""

    product_sku = serializers.CharField(source="product.sku", read_only=True, default=None)

    class Meta:
        model = Forecast
        fields = [
            "id",
            "forecast_run",
            "product",
            "product_sku",
            "forecast_date",
            "predicted_value",
            "lower_bound",
            "upper_bound",
            "actual_value",
        ]


class ForecastRunListSerializer(serializers.ModelSerializer):
    """Summary serializer for forecast runs."""

    selected_algorithm = serializers.CharField(source="selected_model.algorithm", read_only=True, default=None)
    selected_model_name = serializers.CharField(source="selected_model.name", read_only=True, default=None)
    product_sku = serializers.CharField(source="product.sku", read_only=True, default=None)
    product_name = serializers.CharField(source="product.name", read_only=True, default=None)

    class Meta:
        model = ForecastRun
        fields = [
            "id",
            "product",
            "product_sku",
            "product_name",
            "granularity",
            "horizon_days",
            "target_metric",
            "status",
            "selected_algorithm",
            "selected_model_name",
            "mae",
            "rmse",
            "mape",
            "data_points_count",
            "fallback_message",
            "started_at",
            "completed_at",
            "created_at",
        ]


class ForecastRunDetailSerializer(ForecastRunListSerializer):
    """Full forecast run details including candidate benchmarks, EDA, backtest, and future forecasts."""

    forecasts = ForecastSerializer(many=True, read_only=True)
    selected_model_details = MLModelSerializer(source="selected_model", read_only=True)

    class Meta(ForecastRunListSerializer.Meta):
        fields = ForecastRunListSerializer.Meta.fields + [
            "selected_model_details",
            "all_model_metrics",
            "eda_summary",
            "backtest_results",
            "forecasts",
        ]


class ForecastRunTriggerSerializer(serializers.Serializer):
    """Payload to start a new forecasting run."""

    horizon_days = serializers.ChoiceField(choices=[30, 60, 90], default=30)
    granularity = serializers.ChoiceField(choices=ForecastGranularity.choices, default=ForecastGranularity.DAILY)
    product_id = serializers.UUIDField(required=False, allow_null=True, default=None)
