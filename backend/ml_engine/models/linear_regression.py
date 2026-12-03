"""Feature-based Linear Regression forecaster."""
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from ml_engine.features import (
    FEATURE_COLUMNS_DAILY,
    FEATURE_COLUMNS_MONTHLY,
    build_feature_row,
    build_supervised_dataset,
)
from ml_engine.models.base import BaseForecaster, ForecastOutput


class LinearRegressionForecaster(BaseForecaster):
    """Regularized linear regression using lag, rolling, trend, and calendar features."""

    def __init__(self, granularity: str = "DAILY", alpha: float = 1.0) -> None:
        features = FEATURE_COLUMNS_MONTHLY if granularity == "MONTHLY" else FEATURE_COLUMNS_DAILY
        super().__init__(
            algorithm_code="LINEAR_REG",
            display_name="Linear Regression",
            granularity=granularity,
            hyperparameters={"alpha": alpha},
            features_used=list(features),
        )
        self._model = Ridge(alpha=alpha)
        self._history: list[float] = []
        self._t_start = 0
        self._resid_std = 0.0

    def fit(self, series: pd.Series) -> "LinearRegressionForecaster":
        X, y, _ = build_supervised_dataset(series, granularity=self.granularity)
        if len(X) < 2:
            raise ValueError("Insufficient observations after lag warmup for Linear Regression.")

        self._model.fit(X, y)
        preds = self._model.predict(X)
        self._resid_std = float(np.std(y.to_numpy(dtype=float) - preds))
        self._history = series.to_numpy(dtype=float).tolist()
        self._t_start = len(series)
        return self

    def predict(self, steps: int, start_after: pd.Timestamp) -> ForecastOutput:
        dates = self._future_dates(steps, start_after)
        history = list(self._history)
        preds = []
        for idx, dt in enumerate(dates):
            row = build_feature_row(
                history,
                dt,
                t_idx=self._t_start + idx,
                granularity=self.granularity,
            )
            X_step = pd.DataFrame([row], columns=self.features_used)
            y_hat = max(0.0, float(self._model.predict(X_step)[0]))
            preds.append(y_hat)
            history.append(y_hat)

        pred_arr = np.asarray(preds, dtype=float)
        margin = 1.96 * self._resid_std * np.sqrt(1.0 + np.arange(steps) * 0.05)
        return ForecastOutput(
            dates=dates,
            predicted=pred_arr,
            lower_bound=np.clip(pred_arr - margin, 0.0, None),
            upper_bound=np.clip(pred_arr + margin, 0.0, None),
        )
