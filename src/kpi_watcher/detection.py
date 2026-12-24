"""Statistical screening of daily KPIs against strictly prior history."""
import pandas as pd
from .baseline import METRICS, rolling_baseline

from .config import SeverityConfig


def detect_anomalies(daily: pd.DataFrame, *, config: SeverityConfig = SeverityConfig()) -> pd.DataFrame:
    """Return one evidence row per date and metric, including unscored days.

    A score at or beyond the configured low threshold is flagged. Constant
    history is handled explicitly: any change is flagged, without a z-score.
    """
    baseline = rolling_baseline(daily)
    frames = []
    for metric in METRICS:
        mean = baseline[f"{metric}_baseline_mean"]
        std = baseline[f"{metric}_baseline_std"]
        actual = baseline[metric]
        delta = actual - mean
        ready = mean.notna() & std.notna()
        variable = ready & std.gt(0)
        score = delta.div(std.where(variable))
        flag = (variable & score.abs().ge(config.low)) | (
            ready & std.eq(0) & delta.ne(0))
        status = pd.Series("insufficient_history", index=baseline.index)
        status.loc[ready] = "normal"
        status.loc[flag & delta.gt(0)] = "spike"
        status.loc[flag & delta.lt(0)] = "drop"
        severity = pd.Series('unscored', index=baseline.index)
        severity.loc[ready] = 'normal'
        severity.loc[flag] = 'low'
        severity.loc[flag & score.abs().ge(config.medium)] = 'medium'
        severity.loc[flag & score.abs().ge(config.high)] = 'high'
        severity.loc[flag & std.eq(0)] = 'unrated'
        frames.append(pd.DataFrame({
            "date": baseline["date"], "metric": metric, "actual": actual,
            "baseline_mean": mean, "baseline_std": std,
            "history_days": baseline["history_days"], "delta": delta,
            "z_score": score, "status": status, "is_anomaly": flag, "severity": severity,
        }))
    return pd.concat(frames, ignore_index=True).sort_values(
        ["date", "metric"]).reset_index(drop=True)
