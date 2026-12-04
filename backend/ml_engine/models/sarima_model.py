"""SARIMA statistical seasonal time-series forecaster."""
import warnings

import numpy as np
import pandas as pd

from ml_engine.models.base import BaseForecaster, ForecastOutput


class SARIMAForecaster(BaseForecaster):
    """Seasonal ARIMA (SARIMAX) forecaster capturing weekly or annual cycles."""

    def __init__(self, granularity: str = "DAILY") -> None:
        seasonal_period = 12 if granularity == "MONTHLY" else 7
        order = (1, 1, 1)
        seasonal_order = (1, 0, 1, seasonal_period)
        super().__init__(
            algorithm_code="SARIMA",
            display_name="SARIMA",
            granularity=granularity,
            hyperparameters={"order": list(order), "seasonal_order": list(seasonal_order)},
            features_used=["endogenous_sales_series", f"seasonal_cycle_{seasonal_period}"],
        )
        self.order = order
        self.seasonal_order = seasonal_order
        self._fitted = None

    def fit(self, series: pd.Series) -> "SARIMAForecaster":
        values = series.to_numpy(dtype=float)
        period = self.seasonal_order[3]
        if len(values) < period * 2 + 2:
            raise ValueError(f"SARIMA requires at least {period * 2 + 2} observations for seasonal period {period}.")
        if float(np.std(values)) < 1e-9:
            raise ValueError("Series is constant; SARIMA cannot estimate variance parameters.")

        from statsmodels.tsa.statespace.sarimax import SARIMAX

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                model = SARIMAX(
                    values,
                    order=self.order,
                    seasonal_order=self.seasonal_order,
                    enforce_stationarity=False,
                    enforce_invertibility=False,
                )
                self._fitted = model.fit(disp=False)
            except Exception:
                self.order = (1, 0, 0)
                self.seasonal_order = (0, 1, 1, period)
                self.hyperparameters["order"] = [1, 0, 0]
                self.hyperparameters["seasonal_order"] = [0, 1, 1, period]
                model = SARIMAX(
                    values,
                    order=self.order,
                    seasonal_order=self.seasonal_order,
                    enforce_stationarity=False,
                    enforce_invertibility=False,
                )
                self._fitted = model.fit(disp=False)
        return self

    def predict(self, steps: int, start_after: pd.Timestamp) -> ForecastOutput:
        dates = self._future_dates(steps, start_after)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fc = self._fitted.get_forecast(steps=steps)
            mean = np.clip(np.asarray(fc.predicted_mean, dtype=float), 0.0, None)
            conf = np.asarray(fc.conf_int(alpha=0.05), dtype=float)
            lower = np.clip(conf[:, 0], 0.0, None)
            upper = np.clip(conf[:, 1], 0.0, None)
        return ForecastOutput(dates=dates, predicted=mean, lower_bound=lower, upper_bound=upper)
