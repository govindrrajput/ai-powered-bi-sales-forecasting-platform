"""Celery tasks for asynchronous ML training and forecasting."""
from celery import shared_task

from apps.forecasting.services import execute_forecast_run


@shared_task(name="apps.forecasting.tasks.run_forecast_task")
def run_forecast_task(run_id: str) -> str:
    """Run ML forecasting pipeline for the given ForecastRun ID."""
    run = execute_forecast_run(run_id)
    return str(run.status)
