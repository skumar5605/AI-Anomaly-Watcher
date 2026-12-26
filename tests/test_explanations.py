import unittest
import pandas as pd
from kpi_watcher.explanations import explain_anomaly


class ExplanationTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(date="2026-02-10", metric="orders", actual=3,
                        baseline_mean=23, delta=-20, history_days=28,
                        z_score=-5, status="drop", severity="high")

    def test_evidence(self):
        text = explain_anomaly(self.row)
        for expected in ("3.00", "23.00", "-20.00", "-87.0%", "-5.00", "high"):
            self.assertIn(expected, text)

    def test_warmup(self):
        self.row.update(status="insufficient_history", history_days=2)
        self.assertIn("no anomaly assessment", explain_anomaly(self.row))

    def test_constant(self):
        self.row.update(z_score=float("nan"), severity="unrated")
        self.assertIn("constant history", explain_anomaly(self.row))

    def test_segments(self):
        segments = pd.DataFrame(dict(segment=["West"], actual=[3],
                                     baseline_mean=[23], delta=[-20]))
        self.assertIn("not proven causes", explain_anomaly(
            self.row, segments=segments, dimension="region"))
        segments.loc[0, "actual"] = 4
        with self.assertRaises(ValueError):
            explain_anomaly(self.row, segments=segments, dimension="region")
