"""Prepare anomaly alerts and deduplicate them in an optional local outbox.

No external notifications are sent by this module. A preview is read-only;
recording is an explicit opt-in and creates durable local outbox entries.
"""
from contextlib import closing
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
import sqlite3

import pandas as pd

from .baseline import METRICS
from .explanations import explain_anomaly

SEVERITY_RANK = {"low": 1, "medium": 2, "high": 3}
LABELS = {"revenue": "Revenue (INR)", "orders": "Orders",
          "average_order_value": "Average order value (INR)"}


@dataclass(frozen=True)
class Alert:
    dataset_id: str
    region: str | None
    date: str
    metric: str
    severity: str
    status: str
    actual: float
    baseline_mean: float
    delta: float
    z_score: float | None
    subject: str
    message: str

    @property
    def alert_id(self) -> str:
        # A corrected severity, value or direction does not create a second
        # notification for the same KPI/date/scope. Dataset namespaces keep
        # unrelated sources separate, including real data versus demo data.
        identity = [self.dataset_id, self.region, self.date, self.metric]
        return sha256(json.dumps(identity, ensure_ascii=False,
                                 separators=(",", ":")).encode("utf-8")).hexdigest()

    def to_dict(self) -> dict:
        return {"alert_id": self.alert_id, **asdict(self)}


@dataclass(frozen=True)
class AlertBatch:
    dry_run: bool
    new_alerts: tuple[Alert, ...]
    duplicate_ids: tuple[str, ...]


def generate_alerts(evidence: pd.DataFrame, *, dataset_id: str,
                    region: str | None = None, min_severity: str = "medium",
                    include_unrated: bool = True) -> list[Alert]:
    """Produce alerts from an existing detector result for one scope.

    Medium/high anomalies and constant-history (unrated) anomalies are
    included by default. Supply a stable dataset ID shared across reruns.
    Evidence must come from the indicated region (None means all sales).
    """
    if not isinstance(dataset_id, str) or not dataset_id.strip():
        raise ValueError("dataset_id must be a nonempty string")
    if region is not None and (not isinstance(region, str) or not region.strip()):
        raise ValueError("region must be None or a nonempty string")
    if min_severity not in SEVERITY_RANK:
        raise ValueError("min_severity must be low, medium or high")
    if type(include_unrated) is not bool:
        raise ValueError("include_unrated must be a boolean")
    required = {"date", "metric", "actual", "baseline_mean", "delta",
                "z_score", "history_days", "status", "severity", "is_anomaly"}
    if not required.issubset(evidence.columns) or evidence.columns.has_duplicates:
        raise ValueError("Expected anomaly detector evidence")
    if not pd.api.types.is_bool_dtype(evidence.is_anomaly) or evidence.is_anomaly.isna().any():
        raise ValueError("is_anomaly must contain boolean flags")
    flags = evidence.loc[evidence.is_anomaly].sort_values(["date", "metric"])
    output = []
    for _, row in flags.iterrows():
        severity = row.severity
        if severity not in (*SEVERITY_RANK, "unrated"):
            raise ValueError("Unexpected severity for a flagged anomaly")
        if severity == "unrated":
            if not include_unrated:
                continue
        elif SEVERITY_RANK[severity] < SEVERITY_RANK[min_severity]:
            continue
        if row.metric not in METRICS or row.status not in ("spike", "drop"):
            raise ValueError("Unexpected metric or anomaly status")
        day = pd.Timestamp(row.date)
        if pd.isna(day) or day.tz is not None or day != day.normalize():
            raise ValueError("Expected a calendar date")
        actual, mean, delta = map(float, (row.actual, row.baseline_mean, row.delta))
        if not all(math.isfinite(v) for v in (actual, mean, delta)):
            raise ValueError("Flagged anomalies must have finite KPI evidence")
        score = float(row.z_score)
        if severity == "unrated" and math.isnan(score):
            score = None
        elif not math.isfinite(score):
            raise ValueError("Invalid z-score for flagged anomaly")
        scope = "All regions" if region is None else f"Region: {region}"
        subject = f"[{severity.upper()}] {LABELS[row.metric]} {row.status} | {scope} | {day.date().isoformat()}"
        explanation = explain_anomaly(row)
        message = f"{scope}\n{explanation}\nReview the underlying sales records and business context before taking action."
        output.append(Alert(dataset_id, region, day.date().isoformat(), row.metric,
                            severity, row.status, actual, mean, delta, score,
                            subject, message))
    return output


_SCHEMA = """CREATE TABLE IF NOT EXISTS anomaly_alerts (
    alert_id TEXT PRIMARY KEY NOT NULL,
    payload TEXT NOT NULL,
    recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)"""


def _preview(connection, alerts):
    seen = set()
    if connection is not None and connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='anomaly_alerts'"
    ).fetchone():
        # Read only the IDs requested by this batch; no other payload is loaded.
        for alert in alerts:
            if connection.execute(
                "SELECT 1 FROM anomaly_alerts WHERE alert_id=?", (alert.alert_id,)
            ).fetchone():
                seen.add(alert.alert_id)
    new, duplicates = [], []
    for alert in alerts:
        key = alert.alert_id
        if key in seen:
            duplicates.append(key)
        else:
            new.append(alert)
            seen.add(key)
    return AlertBatch(True, tuple(new), tuple(duplicates))


def publish_alerts(path: str | Path, alerts, *, dry_run: bool = True) -> AlertBatch:
    """Preview or record an alert batch; never send email or network requests.

    Preview does not create or alter a database. Explicit recording stores
    JSON payloads in a single transaction. A primary key prevents duplicate
    records even when two workers attempt to record the same alert.
    """
    if type(dry_run) is not bool:
        raise ValueError("dry_run must be a boolean")
    alerts = tuple(alerts)
    # Validate/serialize before touching the database, so failures cannot
    # create a partial batch. JSON has null (not NaN) for unrated scores.
    if any(not isinstance(alert, Alert) for alert in alerts):
        raise TypeError("Expected Alert objects")
    records = [(alert.alert_id, json.dumps(alert.to_dict(), ensure_ascii=False,
                                          allow_nan=False)) for alert in alerts]
    if not alerts:
        return AlertBatch(dry_run, (), ())
    path = Path(path)
    if dry_run:
        if not path.exists():
            return _preview(None, alerts)
        uri = path.resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as connection:
            return _preview(connection, alerts)

    new, duplicates = [], []
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(_SCHEMA)
        for alert, record in zip(alerts, records):
            cursor = connection.execute(
                "INSERT INTO anomaly_alerts(alert_id, payload) VALUES (?, ?) "
                "ON CONFLICT(alert_id) DO NOTHING", record
            )
            if cursor.rowcount == 1:
                new.append(alert)
            else:
                duplicates.append(alert.alert_id)
    return AlertBatch(False, tuple(new), tuple(duplicates))
