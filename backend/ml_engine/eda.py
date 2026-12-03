"""Exploratory Data Analysis (EDA) and seasonal trend detection."""
from typing import Any

import numpy as np
import pandas as pd


def analyze_time_series(series: pd.Series, granularity: str = "DAILY") -> dict[str, Any]:
    """Compute descriptive statistics, linear trend direction, and seasonality strength."""
    if series.empty:
        return {
            "count": 0,
            "mean": 0.0,
            "std": 0.0,
            "min": 0.0,
            "max": 0.0,
            "zero_ratio": 1.0,
            "trend_direction": "flat",
            "trend_slope_per_period": 0.0,
            "seasonal_lag": 7 if granularity == "DAILY" else 12,
            "seasonality_autocorr": 0.0,
            "has_strong_seasonality": False,
        }

    values = series.to_numpy(dtype=float)
    n = len(values)
    mean_val = float(np.mean(values))
    std_val = float(np.std(values))

    if n >= 2:
        x = np.arange(n, dtype=float)
        slope = float(np.polyfit(x, values, 1)[0])
    else:
        slope = 0.0

    if slope > 0.05 * max(mean_val, 1.0) / max(n, 1):
        direction = "upward"
    elif slope < -0.05 * max(mean_val, 1.0) / max(n, 1):
        direction = "downward"
    else:
        direction = "stable"

    seasonal_lag = 7 if granularity == "DAILY" else 12
    autocorr = 0.0
    if n > seasonal_lag + 2 and std_val > 1e-9:
        ac = series.autocorr(lag=seasonal_lag)
        autocorr = float(ac) if pd.notna(ac) else 0.0

    return {
        "count": n,
        "mean": round(mean_val, 2),
        "std": round(std_val, 2),
        "min": round(float(np.min(values)), 2),
        "max": round(float(np.max(values)), 2),
        "zero_ratio": round(float(np.mean(values == 0.0)), 4),
        "trend_direction": direction,
        "trend_slope_per_period": round(slope, 4),
        "seasonal_lag": seasonal_lag,
        "seasonality_autocorr": round(autocorr, 4),
        "has_strong_seasonality": abs(autocorr) >= 0.25,
    }
