"""Base interface and prediction output container for all forecasting models."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class ForecastOutput:
    """Standardized forecast output with prediction intervals."""

    dates: list[pd.Timestamp]
    predicted: np.ndarray
    lower_bound: np.ndarray
    upper_bound: np.ndarray


@dataclass
class BaseForecaster(ABC):
    """Abstract base class for sales forecasting models."""

    algorithm_code: str
    display_name: str
    granularity: str = "DAILY"
    hyperparameters: dict[str, Any] = field(default_factory=dict)
    features_used: list[str] = field(default_factory=list)

    @abstractmethod
    def fit(self, series: pd.Series) -> "BaseForecaster":
        """Train the model on a continuous chronological training series."""

    @abstractmethod
    def predict(self, steps: int, start_after: pd.Timestamp) -> ForecastOutput:
        """Predict `steps` future periods after `start_after` with 95% confidence bounds."""

    def _future_dates(self, steps: int, start_after: pd.Timestamp) -> list[pd.Timestamp]:
        if self.granularity == "MONTHLY":
            offset = pd.DateOffset(months=1)
            return [start_after + offset * i for i in range(1, steps + 1)]
        return [start_after + pd.Timedelta(days=i) for i in range(1, steps + 1)]
