"""Chronological train-validation-test splitting without data leakage."""
from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class ChronologicalSplit:
    """Strictly time-ordered series splits."""

    train: pd.Series
    validation: pd.Series
    test: pd.Series


def chronological_split(
    series: pd.Series,
    *,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
) -> ChronologicalSplit:
    """Split time series into non-overlapping chronological train, val, and test partitions."""
    n = len(series)
    test_size = max(1, int(round(n * test_ratio)))
    val_size = max(1, int(round(n * val_ratio)))
    train_size = n - val_size - test_size

    if train_size < 4:
        raise ValueError("Time series too short for chronological train/validation/test split.")

    train = series.iloc[:train_size]
    validation = series.iloc[train_size : train_size + val_size]
    test = series.iloc[train_size + val_size :]
    return ChronologicalSplit(train=train, validation=validation, test=test)
