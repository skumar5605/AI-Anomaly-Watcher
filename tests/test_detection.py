import unittest
import pandas as pd
from kpi_watcher.detection import detect_anomalies


def series(values):
    return pd.DataFrame({
        "date": pd.date_range("2026-01-01", periods=len(values)),
        "orders": values, "revenue": [v * 10 for v in values],
        "average_order_value": [10.0] * len(values),
    })


class DetectionTests(unittest.TestCase):
    def orders(self, values):
        return detect_anomalies(series(values)).query("metric == 'orders'")

    def test_spike_and_drop(self):
        for value, status in [(80, "spike"), (0, "drop")]:
            row = self.orders([19, 21] * 14 + [value]).iloc[-1]
            self.assertEqual(row.status, status)
            self.assertTrue(row.is_anomaly)
            self.assertAlmostEqual(row.baseline_mean, 20)

    def test_normal_and_warmup(self):
        result = self.orders([19, 21] * 14 + [20])
        self.assertTrue(result.iloc[:14].status.eq("insufficient_history").all())
        self.assertFalse(result.iloc[:14].is_anomaly.any())
        self.assertEqual(result.iloc[-1].status, "normal")

    def test_constant_history(self):
        for value, status in [(20, "normal"), (21, "spike"), (19, "drop")]:
            row = self.orders([20] * 28 + [value]).iloc[-1]
            self.assertEqual(row.status, status)
            self.assertTrue(pd.isna(row.z_score))

    def test_future_does_not_change_prior_results(self):
        a = self.orders([19, 21] * 14 + [80])
        b = self.orders([19, 21] * 14 + [80, 999])
        pd.testing.assert_frame_equal(a.reset_index(drop=True),
                                      b.iloc[:-1].reset_index(drop=True))

    def test_empty(self):
        self.assertTrue(detect_anomalies(series([20]).iloc[:0]).empty)
