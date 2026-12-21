import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from kpi_watcher.baseline import METRICS, rolling_baseline
from kpi_watcher.ingestion import load_sales
from kpi_watcher.kpis import daily_kpis
from kpi_watcher.storage import store_sales
from kpi_watcher.synthetic import write_dataset


def daily_frame(dates, values):
    return pd.DataFrame({
        "date": pd.to_datetime(dates),
        "revenue": [v * 10 for v in values],
        "orders": values,
        "average_order_value": [10.0 for _ in values],
    })


class BaselineTests(unittest.TestCase):
    def setUp(self):
        self.daily = daily_frame(
            ["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-04"],
            [10, 20, 30, 1000],
        )

    def test_mean_std_and_warmup(self):
        result = rolling_baseline(self.daily, window_days=3, min_history=2)
        self.assertEqual(result.history_days.tolist(), [0, 1, 2, 3])
        self.assertTrue(result.orders_baseline_mean.iloc[:2].isna().all())
        self.assertAlmostEqual(result.orders_baseline_mean.iloc[2], 15.0)
        self.assertAlmostEqual(result.orders_baseline_std.iloc[2], 50 ** 0.5)
        self.assertAlmostEqual(result.orders_baseline_mean.iloc[3], 20.0)
        self.assertAlmostEqual(result.orders_baseline_std.iloc[3], 10.0)
        self.assertEqual(result.average_order_value_baseline_std.iloc[3], 0.0)

    def test_current_and_future_values_do_not_leak(self):
        original = rolling_baseline(self.daily, window_days=3, min_history=2)
        changed = self.daily.copy()
        changed.loc[2:, list(METRICS)] = 99999
        updated = rolling_baseline(changed, window_days=3, min_history=2)
        columns = [c for c in original if "_baseline_" in c]
        pd.testing.assert_frame_equal(original.loc[:2, columns],
                                      updated.loc[:2, columns])

    def test_calendar_window_with_gaps(self):
        daily = daily_frame(
            ["2026-01-01", "2026-01-04", "2026-01-05", "2026-01-07"],
            [10, 20, 30, 40],
        )
        result = rolling_baseline(daily, window_days=3, min_history=2)
        self.assertEqual(result.history_days.tolist(), [0, 1, 1, 2])
        self.assertTrue(pd.isna(result.orders_baseline_mean.iloc[2]))
        self.assertEqual(result.orders_baseline_mean.iloc[3], 25.0)

    def test_sorts_without_changing_input(self):
        unsorted = self.daily.iloc[::-1].copy()
        before = unsorted.copy()
        pd.testing.assert_frame_equal(
            rolling_baseline(unsorted), rolling_baseline(self.daily))
        pd.testing.assert_frame_equal(unsorted, before)

    def test_invalid_input(self):
        bad = [
            self.daily.drop(columns="orders"),
            pd.concat([self.daily, self.daily.iloc[:1]]),
            self.daily.assign(date=pd.NaT),
            self.daily.assign(date=self.daily.date + pd.Timedelta(hours=1)),
            self.daily.assign(revenue=float("inf")),
            self.daily.assign(orders=-1),
            self.daily.assign(orders=float("nan")),
        ]
        for frame in bad:
            with self.subTest(frame=frame), self.assertRaises(ValueError):
                rolling_baseline(frame)
        for window, minimum in [(0, 2), (7, 8), (7, 1), (7.5, 2)]:
            with self.subTest(window=window, minimum=minimum), self.assertRaises(ValueError):
                rolling_baseline(self.daily, window_days=window, min_history=minimum)

    def test_empty_series(self):
        result = rolling_baseline(self.daily.iloc[:0])
        self.assertTrue(result.empty)
        self.assertEqual(str(result.history_days.dtype), "int64")
        self.assertIn("orders_baseline_std", result)

    def test_synthetic_regional_history(self):
        with TemporaryDirectory() as folder:
            folder = Path(folder)
            write_dataset(folder)
            db = folder / "sales.db"
            store_sales(db, load_sales(folder / "sales.csv"))
            west = rolling_baseline(daily_kpis(db, region="West")).set_index("date")
            north = rolling_baseline(daily_kpis(db, region="North")).set_index("date")
            self.assertEqual(west.history_days.loc["2026-02-10"], 28)
            self.assertEqual(west.orders.loc["2026-02-10"], 3)
            self.assertGreater(west.orders_baseline_mean.loc["2026-02-10"], 3)
            self.assertEqual(north.orders.loc["2026-02-25"], 80)
            self.assertLess(north.orders_baseline_mean.loc["2026-02-25"], 80)
            self.assertTrue(west.orders_baseline_mean.iloc[:14].isna().all())
