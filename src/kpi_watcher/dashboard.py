"""Prepare dashboard evidence independently of Streamlit or Plotly."""
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from .contributions import contributions
from .detection import detect_anomalies
from .explanations import explain_anomaly
from .ingestion import load_sales
from .kpis import daily_kpis
from .storage import store_sales
from .synthetic import write_dataset


def build_dashboard(csv_bytes: bytes | None = None) -> dict:
    """Build full-history detector results for all sales and each region.

    None selects the seeded fictional demo. Uploaded CSV bytes use the same
    strict validation pipeline. No ground-truth labels enter the detector.
    The temporary database is removed before returning.
    """
    with TemporaryDirectory(prefix="kpi-dashboard-") as directory:
        path = Path(directory)
        if csv_bytes is None:
            write_dataset(path)
        else:
            (path / "sales.csv").write_bytes(csv_bytes)
        sales = load_sales(path / "sales.csv")
        db = path / "sales.db"
        store_sales(db, sales)

        regions = sorted({sale.region for sale in sales})
        evidence = {}
        for region in [None, *regions]:
            scanned = detect_anomalies(daily_kpis(db, region=region))
            evidence[region] = scanned
            # Overall additive KPI changes can be reconciled by region.
            # Regional and nonadditive results retain detector-only evidence.
            scanned["explanation"] = ""
            for index, row in scanned.loc[scanned.is_anomaly].iterrows():
                if region is None and row.metric in ("revenue", "orders"):
                    segments = contributions(db, row.date, dimension="region", metric=row.metric)
                    explanation = explain_anomaly(row, segments=segments, dimension="region")
                else:
                    explanation = explain_anomaly(row)
                scanned.at[index, "explanation"] = explanation
        return evidence


def select_period(evidence: pd.DataFrame, start, end) -> pd.DataFrame:
    """Filter already-scored evidence; never recalculate the baseline on a slice."""
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    if start > end:
        raise ValueError("Start date must not be after end date")
    return evidence.loc[evidence.date.between(start, end)].copy()


def period_summary(evidence: pd.DataFrame) -> dict:
    """Aggregate actuals across the selected period and count flagged signals."""
    revenue = float(evidence.loc[evidence.metric.eq("revenue"), "actual"].sum())
    orders = int(evidence.loc[evidence.metric.eq("orders"), "actual"].sum())
    return {
        "revenue": revenue,
        "orders": orders,
        "average_order_value": revenue / orders if orders else None,
        "anomalies": int(evidence.is_anomaly.sum()),
        "unscored": int(evidence.status.eq("insufficient_history").sum()),
    }
