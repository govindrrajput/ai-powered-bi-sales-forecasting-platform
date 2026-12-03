"""Feature engineering for regression and tree-based forecasting models."""
import numpy as np
import pandas as pd

FEATURE_COLUMNS_DAILY = [
    "t_idx",
    "day_of_week",
    "day_of_month",
    "month",
    "dow_sin",
    "dow_cos",
    "lag_1",
    "lag_7",
    "rolling_mean_7",
    "rolling_std_7",
]

FEATURE_COLUMNS_MONTHLY = [
    "t_idx",
    "month",
    "month_sin",
    "month_cos",
    "lag_1",
    "lag_3",
    "rolling_mean_3",
    "rolling_std_3",
]


def build_feature_row(
    history: list[float],
    target_date: pd.Timestamp,
    t_idx: int,
    granularity: str = "DAILY",
) -> dict[str, float]:
    """Construct a single-step feature vector strictly from past observations."""
    if granularity == "MONTHLY":
        lag_1 = history[-1] if len(history) >= 1 else 0.0
        lag_3 = history[-3] if len(history) >= 3 else lag_1
        window = history[-3:] if history else [0.0]
        month = float(target_date.month)
        return {
            "t_idx": float(t_idx),
            "month": month,
            "month_sin": float(np.sin(2 * np.pi * month / 12.0)),
            "month_cos": float(np.cos(2 * np.pi * month / 12.0)),
            "lag_1": float(lag_1),
            "lag_3": float(lag_3),
            "rolling_mean_3": float(np.mean(window)),
            "rolling_std_3": float(np.std(window)) if len(window) > 1 else 0.0,
        }

    lag_1 = history[-1] if len(history) >= 1 else 0.0
    lag_7 = history[-7] if len(history) >= 7 else float(np.mean(history)) if history else 0.0
    window = history[-7:] if history else [0.0]
    dow = float(target_date.dayofweek)
    return {
        "t_idx": float(t_idx),
        "day_of_week": dow,
        "day_of_month": float(target_date.day),
        "month": float(target_date.month),
        "dow_sin": float(np.sin(2 * np.pi * dow / 7.0)),
        "dow_cos": float(np.cos(2 * np.pi * dow / 7.0)),
        "lag_1": float(lag_1),
        "lag_7": float(lag_7),
        "rolling_mean_7": float(np.mean(window)),
        "rolling_std_7": float(np.std(window)) if len(window) > 1 else 0.0,
    }


def build_supervised_dataset(
    series: pd.Series,
    granularity: str = "DAILY",
) -> tuple[pd.DataFrame, pd.Series, list[str]]:
    """Build supervised (X, y) matrix strictly preserving chronological order."""
    warmup = 3 if granularity == "MONTHLY" else 7
    feature_names = FEATURE_COLUMNS_MONTHLY if granularity == "MONTHLY" else FEATURE_COLUMNS_DAILY

    values = series.to_numpy(dtype=float)
    dates = series.index
    rows: list[dict[str, float]] = []
    targets: list[float] = []

    for idx in range(warmup, len(values)):
        history = values[:idx].tolist()
        rows.append(build_feature_row(history, dates[idx], t_idx=idx, granularity=granularity))
        targets.append(float(values[idx]))

    X = pd.DataFrame(rows, columns=feature_names)
    y = pd.Series(targets, index=dates[warmup:], dtype=float)
    return X, y, feature_names
