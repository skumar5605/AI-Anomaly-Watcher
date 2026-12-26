"""Deterministic, offline explanations of detector evidence."""
import math
import pandas as pd


def explain_anomaly(row, *, segments=None, dimension=None):
    """Explain one detector row; optional segments must match its scope/date.

    Segment evidence is accepted only for additive KPIs and reconciled totals.
    It describes changes, never causal explanations.
    """
    metric = row["metric"]
    status = row["status"]
    day = pd.Timestamp(row["date"]).date().isoformat()
    actual = float(row["actual"])
    prefix = f"{day}: {metric} was {actual:,.2f}."
    if status == "insufficient_history":
        return prefix + f" Insufficient history ({row['history_days']} observed days); no anomaly assessment."
    mean = float(row["baseline_mean"])
    delta = float(row["delta"])
    message = prefix + f" Prior mean {mean:,.2f} over {row['history_days']} observed days; change {delta:+,.2f}."
    if mean != 0:
        message += f" ({100 * delta / mean:+.1f}%)."
    score = float(row["z_score"])
    if math.isfinite(score):
        message += f" Z-score {score:+.2f}."
    else:
        message += " Z-score unavailable (constant history)."
    message += f" Status: {status}; severity: {row['severity']}."
    if segments is not None:
        if metric not in ("revenue", "orders") or dimension not in ("region", "category"):
            raise ValueError("Unsupported segment evidence")
        if not all(math.isclose(float(segments[c].sum()), v, rel_tol=1e-9, abs_tol=1e-6)
                   for c, v in (("actual", actual), ("baseline_mean", mean), ("delta", delta))):
            raise ValueError("Segment totals do not reconcile with detector evidence")
        ranked = segments.assign(magnitude=segments.delta.abs()).sort_values(
            ["magnitude", "segment"], ascending=[False, True])
        for _, item in ranked.head(3).iterrows():
            message += f" {dimension} {item.segment}: change {item.delta:+,.2f}."
        message += " Segment changes are descriptive, not proven causes."
    return message
