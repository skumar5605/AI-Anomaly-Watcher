"""Run a complete CSV snapshot through the local monitoring pipeline."""
import argparse
import csv
from datetime import date
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

from .alerts import generate_alerts, publish_alerts
from .dashboard import build_dashboard
from .synthetic import write_dataset


def run_monitor(csv_path, outbox, *, dataset_id, dry_run=True,
                min_severity="medium", include_unrated=True, since=None):
    """Scan all observed dates, or filter alerts after full-history detection."""
    if since is not None:
        parsed = date.fromisoformat(since)
        if parsed.isoformat() != since:
            raise ValueError("--since must use YYYY-MM-DD")
        since = parsed.isoformat()
    if Path(csv_path).resolve() == Path(outbox).resolve():
        raise ValueError("Input and outbox must be separate files")
    evidence = build_dashboard(Path(csv_path).read_bytes())
    alerts = []
    for region, frame in evidence.items():
        alerts.extend(generate_alerts(
            frame, dataset_id=dataset_id, region=region,
            min_severity=min_severity, include_unrated=include_unrated))
    if since is not None:
        alerts = [a for a in alerts if a.date >= since]
    batch = publish_alerts(outbox, alerts, dry_run=dry_run)
    return {"dry_run": batch.dry_run, "scopes": len(evidence),
            "eligible": len(alerts), "new_count": len(batch.new_alerts),
            "duplicate_count": len(batch.duplicate_ids),
            "alerts": [a.to_dict() for a in batch.new_alerts]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--csv", type=Path)
    source.add_argument("--demo", action="store_true")
    parser.add_argument("--dataset-id")
    parser.add_argument("--outbox", type=Path, default=Path("alerts.db"))
    parser.add_argument("--record", action="store_true",
                        help="Explicitly record local alerts; never send externally")
    parser.add_argument("--min-severity", choices=["low", "medium", "high"], default="medium")
    parser.add_argument("--exclude-unrated", action="store_true")
    parser.add_argument("--since", help="Earliest alert date (YYYY-MM-DD)")
    args = parser.parse_args(argv)
    if args.csv is not None and not args.dataset_id:
        parser.error("--csv requires a stable --dataset-id")
    if args.csv is not None and args.dataset_id == "retail-demo":
        parser.error("retail-demo is reserved for synthetic data")
    if args.demo and args.dataset_id not in (None, "retail-demo"):
        parser.error("--demo uses the retail-demo dataset ID")
    options = dict(dataset_id=args.dataset_id or "retail-demo",
                   dry_run=not args.record, min_severity=args.min_severity,
                   include_unrated=not args.exclude_unrated, since=args.since)
    try:
        if args.demo:
            with TemporaryDirectory() as folder:
                write_dataset(folder)
                result = run_monitor(Path(folder) / "sales.csv", args.outbox, **options)
        else:
            result = run_monitor(args.csv, args.outbox, **options)
    except (ValueError, OSError, sqlite3.Error, csv.Error) as exc:
        parser.exit(2, f"Monitoring failed: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
