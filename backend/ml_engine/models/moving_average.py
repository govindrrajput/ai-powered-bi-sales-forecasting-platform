"""Moving average baseline forecaster."""
import numpy as np
import pandas as pd

from ml_engine.models.base import BaseForecaster, ForecastOutput


class MovingAverageForecaster(BaseForecaster):
    """Rolling window moving average baseline with empirical residual intervals."""

    def __init__(self, granularity: str = "DAILY", window: int | None = None) -> None:
        win = window or (3 if granularity == "MONTHLY" else 7)
        super().__init__(
            algorithm_code="MOVING_AVG",
            display_name="Moving Average Baseline",
            granularity=granularity,
            hyperparameters={"window": win},
            features_used=[f"rolling_mean_{win}"],
        )
        self.window = win
        self._last_mean = 0.0
        self._resid_std = 0.0

    def fit(self, series: pd.Series) -> "MovingAverageForecaster":
        values = series.to_numpy(dtype=float)
        tail = values[-self.window :] if len(values) >= self.window else values
        self._last_mean = float(np.mean(tail)) if len(tail) else 0.0

        if len(values) > self.window:
            rolling_preds = pd.Series(values).rolling(self.window).mean().shift(1).dropna().to_numpy()
            actuals = values[self.window :]
            residuals = actuals - rolling_preds
            self._resid_std = float(np.std(residuals)) if len(residuals) else 0.0
        else:
            self._resid_std = float(np.std(values)) if len(values) > 1 else 0.0
        return self

    def predict(self, steps: int, start_after: pd.Timestamp) -> ForecastOutput:
        dates = self._future_dates(steps, start_after)
        preds = np.full(steps, max(0.0, self._last_mean), dtype=float)
        margin = 1.96 * self._resid_std * np.sqrt(np.arange(1, steps + 1) / max(self.window, 1))
        lower = np.clip(preds - margin, 0.0, None)
        upper = np.clip(preds + margin, 0.0, None)
        return ForecastOutput(dates=dates, predicted=preds, lower_bound=lower, upper_bound=upper)
