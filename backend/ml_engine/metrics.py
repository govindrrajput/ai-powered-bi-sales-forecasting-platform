"""Evaluation metrics (MAE, RMSE, and zero-safe MAPE) for forecasting models."""
import math

import numpy as np


def compute_metrics(y_true: np.ndarray | list[float], y_pred: np.ndarray | list[float]) -> dict[str, float]:
    """Compute MAE, RMSE, and zero-safe MAPE on aligned arrays."""
    actual = np.asarray(y_true, dtype=float)
    pred = np.asarray(y_pred, dtype=float)

    if len(actual) == 0:
        return {"mae": 0.0, "rmse": 0.0, "mape": 0.0}

    errors = actual - pred
    mae = float(np.mean(np.abs(errors)))
    rmse = float(math.sqrt(np.mean(np.square(errors))))

    non_zero_mask = actual > 1e-9
    if np.any(non_zero_mask):
        mape = float(np.mean(np.abs(errors[non_zero_mask] / actual[non_zero_mask])) * 100.0)
    else:
        # Symmetric MAPE fallback when all actual values in the window are zero
        denom = np.abs(actual) + np.abs(pred)
        valid = denom > 1e-9
        mape = float(np.mean(2.0 * np.abs(errors[valid]) / denom[valid]) * 100.0) if np.any(valid) else 0.0

    return {
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "mape": round(mape, 4),
    }
