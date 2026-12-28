import unittest
from datetime import date

import pandas as pd

from kpi_watcher.dashboard import build_dashboard, period_summary, select_period


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence = build_dashboard()

    def test_demo_scope_and_totals(self):
        self.assertEqual(set(self.evidence), {None, "East", "North", "South", "West"})
        overall = self.evidence[None]
        self.assertEqual(len(overall), 90 * 3)
        summary = period_summary(overall)
        self.assertEqual(summary["orders"], 8130)
        self.assertEqual(summary["revenue"], 32569973)
        self.assertAlmostEqual(summary["average_order_value"], 32569973 / 8130)
        self.assertEqual(summary["unscored"], 14 * 3)
        self.assertEqual(sum(period_summary(self.evidence[r])["orders"] for r in self.evidence if r is not None), 8130)

    def test_injected_anomalies_and_explanations(self):
        for region, day, actual, status in [
            ("West", "2026-02-10", 3, "drop"),
            ("North", "2026-02-25", 80, "spike"),
        ]:
            data = self.evidence[region]
            row = data.loc[(data.date.eq(pd.Timestamp(day))) & data.metric.eq("orders")].iloc[0]
            self.assertEqual(row.actual, actual)
            self.assertEqual(row.status, status)
            self.assertTrue(row.is_anomaly)
            self.assertIn("Prior mean", row.explanation)
        overall = self.evidence[None]
        for explanation in overall.loc[overall.is_anomaly & overall.metric.isin(["orders", "revenue"]), "explanation"]:
            self.assertIn("not proven causes", explanation)

    def test_period_keeps_full_history(self):
        original = self.evidence["West"]
        day = date(2026, 2, 10)
        selected = select_period(original, day, day)
        pd.testing.assert_frame_equal(selected, original.loc[original.date.eq(pd.Timestamp(day))])
        self.assertTrue(selected.loc[selected.metric.eq("orders"), "is_anomaly"].item())
        self.assertEqual(period_summary(selected)["orders"], 3)
        self.assertEqual(period_summary(selected)["unscored"], 0)

    def test_empty_and_reversed_period(self):
        empty = select_period(self.evidence[None], "2025-01-01", "2025-01-02")
        self.assertIsNone(period_summary(empty)["average_order_value"])
        self.assertEqual(period_summary(empty)["anomalies"], 0)
        with self.assertRaises(ValueError):
            select_period(self.evidence[None], "2026-03-01", "2026-02-01")

    def test_uploaded_csv_and_invalid_file(self):
        content = (b"order_id,date,region,category,quantity,unit_price,revenue\n"
                   b"A,2026-01-01,Custom,Grocery,2,30,60\n"
                   b"B,2026-01-01,Custom,Clothing,1,40,40\n")
        result = build_dashboard(content)
        self.assertEqual(set(result), {None, "Custom"})
        self.assertEqual(period_summary(result[None]), {
            "revenue": 100.0, "orders": 2, "average_order_value": 50.0,
            "anomalies": 0, "unscored": 3,
        })
        with self.assertRaises(ValueError):
            build_dashboard(b"wrong,header\n1,2\n")


if __name__ == "__main__":
    unittest.main()
