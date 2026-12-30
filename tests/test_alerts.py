import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import sqlite3
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pandas as pd

from kpi_watcher.alerts import generate_alerts, publish_alerts
from kpi_watcher.dashboard import build_dashboard
from kpi_watcher.detection import detect_anomalies


class AlertsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence = build_dashboard()
        cls.north = generate_alerts(cls.evidence["North"], dataset_id="retail-demo",
                                    region="North", min_severity="low")
        cls.west = generate_alerts(cls.evidence["West"], dataset_id="retail-demo",
                                   region="West", min_severity="low")

    def test_demo_alerts_have_evidence(self):
        spike = next(a for a in self.north if a.date == "2026-02-25" and a.metric == "orders")
        drop = next(a for a in self.west if a.date == "2026-02-10" and a.metric == "orders")
        self.assertEqual((spike.actual, spike.status, spike.severity), (80, "spike", "high"))
        self.assertEqual((drop.actual, drop.status), (3, "drop"))
        self.assertIn("Region: North", spike.subject)
        self.assertIn("Prior mean", spike.message)
        self.assertIn("Review the underlying sales records", spike.message)
        self.assertNotEqual(spike.alert_id, drop.alert_id)

    def test_severity_filter_and_warmup(self):
        evidence = self.evidence["West"]
        selected = generate_alerts(evidence, dataset_id="demo", region="West")
        self.assertTrue(all(a.severity in ("medium", "high", "unrated") for a in selected))
        all_alerts = generate_alerts(evidence, dataset_id="demo", region="West", min_severity="low")
        self.assertEqual(len(all_alerts), int(evidence.is_anomaly.sum()))
        empty = generate_alerts(evidence.loc[evidence.status.eq("insufficient_history")],
                                dataset_id="demo")
        self.assertEqual(empty, [])

    def test_constant_history_serialization_and_opt_out(self):
        daily = pd.DataFrame({
            "date": pd.date_range("2026-01-01", periods=15),
            "revenue": [100] * 14 + [0],
            "orders": [10] * 14 + [1],
            "average_order_value": [10] * 14 + [0],
        })
        evidence = detect_anomalies(daily)
        alerts = generate_alerts(evidence, dataset_id="constant")
        self.assertEqual(len(alerts), 3)
        self.assertTrue(all(a.severity == "unrated" and a.z_score is None for a in alerts))
        self.assertEqual(generate_alerts(evidence, dataset_id="constant", include_unrated=False), [])
        self.assertIn('"z_score": null', json.dumps(alerts[0].to_dict(), allow_nan=False))

    def test_stable_identity_and_namespace(self):
        original = self.north[0]
        self.assertEqual(original.alert_id,
                         replace(original, severity="low", actual=99, status="drop").alert_id)
        for revised in (replace(original, region=None), replace(original, region="All regions"),
                        replace(original, dataset_id="other"), replace(original, date="2099-01-01")):
            self.assertNotEqual(original.alert_id, revised.alert_id)

    def test_preview_is_read_only_and_deduplicated(self):
        a = self.north[0]
        with TemporaryDirectory() as folder:
            path = Path(folder) / "outbox.db"
            result = publish_alerts(path, [a, a])
            self.assertTrue(result.dry_run)
            self.assertEqual(result.new_alerts, (a,))
            self.assertEqual(result.duplicate_ids, (a.alert_id,))
            self.assertFalse(path.exists())
            self.assertEqual(publish_alerts(path, [], dry_run=False).new_alerts, ())
            self.assertFalse(path.exists())

    def test_record_replay_and_preview_existing(self):
        a, b = self.north[0], self.west[0]
        with TemporaryDirectory() as folder:
            path = Path(folder) / "alerts.db"
            result = publish_alerts(path, [a, a], dry_run=False)
            self.assertFalse(result.dry_run)
            self.assertEqual(result.new_alerts, (a,))
            self.assertEqual(result.duplicate_ids, (a.alert_id,))
            before = path.read_bytes()
            preview = publish_alerts(path, [a, b])
            self.assertEqual(preview.new_alerts, (b,))
            self.assertEqual(preview.duplicate_ids, (a.alert_id,))
            self.assertEqual(path.read_bytes(), before)
            second = publish_alerts(path, [replace(a, actual=99), b], dry_run=False)
            self.assertEqual(second.new_alerts, (b,))
            self.assertEqual(second.duplicate_ids, (a.alert_id,))
            with closing(sqlite3.connect(path)) as conn:
                rows = conn.execute("SELECT alert_id, payload FROM anomaly_alerts").fetchall()
            self.assertEqual(len(rows), 2)
            self.assertEqual(json.loads(dict(rows)[a.alert_id])["actual"], a.actual)

    def test_invalid_input_fails_before_writing(self):
        with self.assertRaises(ValueError):
            generate_alerts(self.evidence[None], dataset_id="")
        with self.assertRaises(ValueError):
            generate_alerts(self.evidence[None], dataset_id="demo", min_severity="urgent")
        with self.assertRaises(ValueError):
            generate_alerts(pd.DataFrame(), dataset_id="demo")
        with TemporaryDirectory() as folder:
            path = Path(folder) / "alerts.db"
            with self.assertRaises(ValueError):
                publish_alerts(path, [self.north[0], replace(self.west[0], actual=float("nan"))],
                               dry_run=False)
            self.assertFalse(path.exists())

    def test_concurrent_writers_record_once(self):
        a = self.north[0]
        with TemporaryDirectory() as folder:
            path = Path(folder) / "alerts.db"
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(
                    lambda _: publish_alerts(path, [a], dry_run=False), range(2)))
            self.assertEqual(sum(len(result.new_alerts) for result in results), 1)
            self.assertEqual(sum(len(result.duplicate_ids) for result in results), 1)

    def test_database_error_rolls_back_batch(self):
        a, b = self.north[0], self.west[0]
        with TemporaryDirectory() as folder:
            path = Path(folder) / "alerts.db"
            with closing(sqlite3.connect(path)) as conn, conn:
                conn.execute("CREATE TABLE anomaly_alerts (alert_id TEXT PRIMARY KEY, payload TEXT)")
                conn.execute("CREATE TRIGGER reject_west BEFORE INSERT ON anomaly_alerts "
                             "WHEN NEW.alert_id = '" + b.alert_id + "' "
                             "BEGIN SELECT RAISE(ABORT, 'test rejection'); END")
            with self.assertRaises(sqlite3.IntegrityError):
                publish_alerts(path, [a, b], dry_run=False)
            with closing(sqlite3.connect(path)) as conn:
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM anomaly_alerts").fetchone()[0], 0)

    def test_distinct_dataset_and_scope_are_recorded(self):
        a = self.north[0]
        b = replace(a, dataset_id="a-different-source")
        c = replace(a, region=None)
        with TemporaryDirectory() as folder:
            result = publish_alerts(Path(folder) / "alerts.db", [a, b, c], dry_run=False)
            self.assertEqual(len(result.new_alerts), 3)
            self.assertEqual(result.duplicate_ids, ())


if __name__ == "__main__":
    unittest.main()
