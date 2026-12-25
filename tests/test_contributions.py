import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from kpi_watcher.contributions import contributions


class ContributionTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name) / "sales.db"
        with sqlite3.connect(self.db) as conn:
            conn.execute("CREATE TABLE sales (date TEXT, region TEXT, category TEXT, revenue INTEGER)")
            conn.executemany("INSERT INTO sales VALUES (?,?,?,?)", [
                ("2026-01-01", "West", "A", 10),
                ("2026-01-02", "West", "A", 20),
                ("2026-01-03", "North", "B", 50),
                ("2026-01-04", "North", "B", 999),
            ])

    def test_reconciliation_and_new_segment(self):
        for dimension in ("region", "category"):
            result = contributions(self.db, "2026-01-03", dimension=dimension, min_history=2)
            self.assertAlmostEqual(result.delta.sum(), 35)
            self.assertEqual(result.iloc[0].delta, 50)
            self.assertEqual(result.iloc[1].delta, -15)

    def test_orders(self):
        result = contributions(self.db, "2026-01-03", metric="orders", min_history=2)
        self.assertEqual(result.delta.sum(), 0)
        self.assertEqual(result.absolute_delta.sum(), 2)

    def test_missing_history_and_invalid_metric(self):
        for kwargs in ({}, {"metric": "average_order_value"}, {"dimension": "bad"}):
            with self.assertRaises(ValueError):
                contributions(self.db, "2026-01-03", **kwargs)
