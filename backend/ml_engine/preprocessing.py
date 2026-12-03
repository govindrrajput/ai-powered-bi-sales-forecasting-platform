"""Time-series cleaning, aggregation, and missing-date imputation for sales forecasting."""
from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class PreparedSeries:
    """Validated continuous time series ready for EDA and modeling."""

    series: pd.Series  # DatetimeIndex -> float values
    granularity: str  # "DAILY" or "MONTHLY"
    raw_observations: int
    total_periods: int
    missing_periods_filled: int


def prepare_sales_series(
    records: list[dict],
    *,
    granularity: str = "DAILY",
    date_col: str = "date",
    value_col: str = "value",
) -> PreparedSeries:
    """Clean historical sales records, aggregate, and fill missing calendar dates with 0.0."""
    if not records:
        empty = pd.Series(dtype=float, index=pd.DatetimeIndex([], name="date"))
        return PreparedSeries(
            series=empty,
            granularity=granularity,
            raw_observations=0,
            total_periods=0,
            missing_periods_filled=0,
        )

    df = pd.DataFrame(records)
    df[date_col] = pd.to_datetime(df[date_col], utc=True).dt.tz_convert(None).dt.normalize()
    df[value_col] = pd.to_numeric(df[value_col], errors="coerce").fillna(0.0).clip(lower=0.0)

    freq = "MS" if granularity == "MONTHLY" else "D"
    if granularity == "MONTHLY":
        df[date_col] = df[date_col].dt.to_period("M").dt.to_timestamp()

    aggregated = df.groupby(date_col)[value_col].sum().sort_index()
    raw_count = int(len(aggregated))

    full_index = pd.date_range(start=aggregated.index.min(), end=aggregated.index.max(), freq=freq)
    continuous = aggregated.reindex(full_index, fill_value=0.0).astype(float)
    continuous.index.name = "date"

    return PreparedSeries(
        series=continuous,
        granularity=granularity,
        raw_observations=raw_count,
        total_periods=int(len(continuous)),
        missing_periods_filled=max(0, int(len(continuous)) - raw_count),
    )
