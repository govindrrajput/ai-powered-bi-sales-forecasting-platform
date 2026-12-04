"""ARIMA statistical time-series forecaster."""
import warnings

import numpy as np
import pandas as pd

from ml_engine.models.base import BaseForecaster, ForecastOutput


class ARIMAForecaster(BaseForecaster):
    """ARIMA(p,d,q) forecaster using statsmodels."""

    def __init__(self, granularity: str = "DAILY", order: tuple[int, int, int] = (1, 1, 1)) -> None:
        super().__init__(
            algorithm_code="ARIMA",
            display_name="ARIMA",
            granularity=granularity,
            hyperparameters={"order": list(order)},
            features_used=["endogenous_sales_series"],
        )
        self.order = order
        self._fitted = None

    def fit(self, series: pd.Series) -> "ARIMAForecaster":
        values = series.to_numpy(dtype=float)
        if len(values) < 8:
            raise ValueError("ARIMA requires at least 8 observations.")
        if float(np.std(values)) < 1e-9:
            raise ValueError("Series is constant; ARIMA cannot estimate variance parameters.")

        from statsmodels.tsa.arima.model import ARIMA

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                model = ARIMA(values, order=self.order)
                self._fitted = model.fit()
            except Exception:
                self.order = (1, 0, 0)
                self.hyperparameters["order"] = [1, 0, 0]
                self._fitted = ARIMA(values, order=self.order).fit()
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
