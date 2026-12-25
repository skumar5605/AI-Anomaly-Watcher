"""Additive segment contributions to daily revenue and order changes."""
import sqlite3
from contextlib import closing
from pathlib import Path
import pandas as pd


def contributions(path, day, *, dimension="region", metric="revenue",
                  window_days=28, min_history=14):
    """Compare segment totals against the same observed prior dates.

    Missing segments on observed dates count as zero; entirely missing dates
    are excluded. Assumes complete coverage on observed dates. Each dimension
    reconciles separately to the overall additive KPI change.
    """
    if dimension not in ("region", "category") or metric not in ("revenue", "orders"):
        raise ValueError("Unsupported dimension or additive metric")
    if type(window_days) is not int or type(min_history) is not int or not 2 <= min_history <= window_days:
        raise ValueError("Invalid history window")
    target = pd.Timestamp(day)
    if pd.isna(target) or target.tz is not None or target != target.normalize():
        raise ValueError("Expected a calendar date")
    start = (target - pd.Timedelta(days=window_days)).date().isoformat()
    end = target.date().isoformat()
    agg = "SUM(revenue)" if metric == "revenue" else "COUNT(*)"
    query = f"SELECT date, {dimension} AS segment, {agg} AS value FROM sales WHERE date BETWEEN ? AND ? GROUP BY date, {dimension}"
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        data = pd.read_sql_query(query, conn, params=(start, end))
    if end not in set(data.date):
        raise ValueError("Evaluation date has no observed sales")
    wide = data.pivot(index="date", columns="segment", values="value").fillna(0)
    history = wide.loc[wide.index < end]
    if len(history) < min_history:
        raise ValueError("Insufficient observed history")
    actual = wide.loc[end]
    expected = history.mean()
    result = pd.DataFrame({"actual": actual, "baseline_mean": expected})
    result["delta"] = result.actual - result.baseline_mean
    result["history_days"] = len(history)
    result["absolute_delta"] = result.delta.abs()
    return result.reset_index().sort_values(["absolute_delta", "segment"], ascending=[False, True]).reset_index(drop=True)
