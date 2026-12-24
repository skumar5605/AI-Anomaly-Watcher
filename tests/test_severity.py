import unittest
from kpi_watcher.config import SeverityConfig
from kpi_watcher.detection import detect_anomalies
from test_detection import series

class SeverityTests(unittest.TestCase):
    def test_invalid_thresholds(self):
        for args in [(0,4,5),(3,3,5),(3,5,4),(3,4,float('inf'))]:
            with self.assertRaises(ValueError):
                SeverityConfig(*args)

    def test_default_high(self):
        row = detect_anomalies(series([19,21]*14+[80])).query("metric == 'orders'").iloc[-1]
        self.assertEqual(row.severity, 'high')

    def test_custom_threshold(self):
        row = detect_anomalies(series([19,21]*14+[24]), config=SeverityConfig(5,6,7)).query("metric == 'orders'").iloc[-1]
        self.assertEqual(row.severity, 'normal')
        self.assertFalse(row.is_anomaly)

    def test_unrated_and_warmup(self):
        rows = detect_anomalies(series([20]*28+[21])).query("metric == 'orders'")
        self.assertEqual(rows.iloc[0].severity, 'unscored')
        self.assertEqual(rows.iloc[-1].severity, 'unrated')
