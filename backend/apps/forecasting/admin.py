"""Admin registration for MLModel, ForecastRun, and Forecast."""
from django.contrib import admin

from apps.forecasting.models import Forecast, ForecastRun, MLModel


@admin.register(MLModel)
class MLModelAdmin(admin.ModelAdmin):
    list_display = ("name", "algorithm", "version", "organization", "trained_at")
    list_filter = ("algorithm", "organization")


@admin.register(ForecastRun)
class ForecastRunAdmin(admin.ModelAdmin):
    list_display = ("id", "organization", "product", "granularity", "horizon_days", "status", "rmse", "completed_at")
    list_filter = ("status", "granularity", "organization")


@admin.register(Forecast)
class ForecastAdmin(admin.ModelAdmin):
    list_display = ("forecast_date", "product", "predicted_value", "lower_bound", "upper_bound")
    list_filter = ("organization",)
