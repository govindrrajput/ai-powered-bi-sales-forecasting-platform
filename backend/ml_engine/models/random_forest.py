"""Random Forest Regression forecaster with ensemble uncertainty intervals."""
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from ml_engine.features import (
    FEATURE_COLUMNS_DAILY,
    FEATURE_COLUMNS_MONTHLY,
    build_feature_row,
    build_supervised_dataset,
)
from ml_engine.models.base import BaseForecaster, ForecastOutput


class RandomForestForecaster(BaseForecaster):
    """Random Forest Regressor with recursive forecasting and tree-spread intervals."""

    def __init__(
        self,
        granularity: str = "DAILY",
        n_estimators: int = 100,
        max_depth: int = 8,
        random_state: int = 42,
    ) -> None:
        features = FEATURE_COLUMNS_MONTHLY if granularity == "MONTHLY" else FEATURE_COLUMNS_DAILY
        super().__init__(
            algorithm_code="RANDOM_FOREST",
            display_name="Random Forest",
            granularity=granularity,
            hyperparameters={
                "n_estimators": n_estimators,
                "max_depth": max_depth,
                "random_state": random_state,
            },
            features_used=list(features),
        )
        self._model = RandomForestRegressor(
            n_estimators=n_estimators,
            max_depth=max_depth,
            random_state=random_state,
            n_jobs=1,
        )
        self._history: list[float] = []
        self._t_start = 0
        self._resid_std = 0.0

    def fit(self, series: pd.Series) -> "RandomForestForecaster":
        X, y, _ = build_supervised_dataset(series, granularity=self.granularity)
        if len(X) < 3:
            raise ValueError("Insufficient observations after lag warmup for Random Forest.")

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
        stds = []

        for idx, dt in enumerate(dates):
            row = build_feature_row(
                history,
                dt,
                t_idx=self._t_start + idx,
                granularity=self.granularity,
            )
            X_step = pd.DataFrame([row], columns=self.features_used)
            tree_preds = np.array([est.predict(X_step.to_numpy())[0] for est in self._model.estimators_], dtype=float)
            y_hat = max(0.0, float(np.mean(tree_preds)))
            spread = float(np.hypot(np.std(tree_preds), self._resid_std))
            preds.append(y_hat)
            stds.append(spread)
            history.append(y_hat)

        pred_arr = np.asarray(preds, dtype=float)
        margin = 1.96 * np.asarray(stds, dtype=float)
        return ForecastOutput(
            dates=dates,
            predicted=pred_arr,
            lower_bound=np.clip(pred_arr - margin, 0.0, None),
            upper_bound=np.clip(pred_arr + margin, 0.0, None),
        )
