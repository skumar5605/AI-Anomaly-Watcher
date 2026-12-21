"""Historical KPI baselines using only observations before each date."""
import pandas as pd

METRICS = ("revenue", "orders", "average_order_value")


def rolling_baseline(
    daily: pd.DataFrame, *, window_days: int = 28, min_history: int = 14
) -> pd.DataFrame:
    """Add historical mean, sample standard deviation and observation count.

    For each date D, the baseline uses observed days in [D-window_days, D).
    Missing dates are not imputed. Mean and standard deviation are unavailable
    (NaN) until min_history observations exist. Input must represent one daily
    series (all sales or one region), with one row per calendar date.
    """
    if (type(window_days) is not int or type(min_history) is not int
            or not 2 <= min_history <= window_days):
        raise ValueError("Require integer 2 <= min_history <= window_days")
    required = {"date", *METRICS}
    if not required.issubset(daily.columns) or daily.columns.has_duplicates:
        raise ValueError("Expected unique daily KPI columns")
    dates = daily["date"]
    if (not pd.api.types.is_datetime64_any_dtype(dates)
            or dates.dt.tz is not None or dates.isna().any()
            or not dates.eq(dates.dt.normalize()).all()
            or dates.duplicated().any()):
        raise ValueError("Dates must be unique, valid, timezone-naive calendar dates")
    for metric in METRICS:
        values = daily[metric]
        if (not pd.api.types.is_numeric_dtype(values)
                or pd.api.types.is_bool_dtype(values)
                or pd.api.types.is_complex_dtype(values)
                or values.isna().any()
                or values.isin([float("inf"), float("-inf")]).any()
                or (values < 0).any()):
            raise ValueError(f"Invalid nonnegative numeric KPI: {metric}")

    result = daily.sort_values("date").reset_index(drop=True).copy()
    indexed = result.set_index("date")
    # Offset windows are calendar days, not a fixed number of rows.
    # closed="left" excludes today's value from its own baseline.
    window = f"{window_days}D"
    history = indexed["orders"].rolling(window, closed="left", min_periods=1)
    result["history_days"] = history.count().fillna(0).astype("int64").to_numpy()
    for metric in METRICS:
        prior = indexed[metric].rolling(
            window, closed="left", min_periods=min_history
        )
        result[f"{metric}_baseline_mean"] = prior.mean().to_numpy()
        result[f"{metric}_baseline_std"] = prior.std(ddof=1).to_numpy()
    return result
