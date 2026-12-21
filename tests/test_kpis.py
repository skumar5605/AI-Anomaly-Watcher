import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from kpi_watcher.ingestion import Sale, load_sales
from kpi_watcher.kpis import daily_kpis
from kpi_watcher.storage import store_sales
from kpi_watcher.synthetic import write_dataset


class KPITests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.db = self.folder / "sales.db"

    def store_example(self):
        store_sales(self.db, [
            Sale("C", date(2026, 1, 3), "West", "Clothing", 1, 150, 150),
            Sale("A", date(2026, 1, 1), "West", "Grocery", 2, 100, 200),
            Sale("B", date(2026, 1, 1), "North", "Grocery", 1, 101, 101),
        ])

    def test_daily_totals_and_ordered_dates(self):
        self.store_example()
        result = daily_kpis(self.db)
        self.assertEqual(list(result.columns),
                         ["date", "revenue", "orders", "average_order_value"])
        self.assertEqual(result["date"].tolist(),
                         [pd.Timestamp("2026-01-01"), pd.Timestamp("2026-01-03")])
        self.assertEqual(result["revenue"].tolist(), [301, 150])
        self.assertEqual(result["orders"].tolist(), [2, 1])
        self.assertEqual(result["average_order_value"].tolist(), [150.5, 150.0])

    def test_region_filter(self):
        self.store_example()
        west = daily_kpis(self.db, region="West")
        self.assertEqual(west["revenue"].tolist(), [200, 150])
        self.assertEqual(west["orders"].tolist(), [1, 1])
        self.assertTrue(daily_kpis(self.db, region="' OR 1=1 --").empty)

    def test_empty_result_has_stable_schema(self):
        self.store_example()
        empty = daily_kpis(self.db, region="Unknown")
        self.assertTrue(empty.empty)
        self.assertTrue(pd.api.types.is_datetime64_any_dtype(empty["date"]))
        self.assertEqual(str(empty["orders"].dtype), "int64")
        self.assertEqual(str(empty["average_order_value"].dtype), "float64")

    def test_nonexistent_database_is_not_created(self):
        import sqlite3
        with self.assertRaises(sqlite3.OperationalError):
            daily_kpis(self.db)
        self.assertFalse(self.db.exists())

    def test_generated_csv_to_kpis(self):
        n = write_dataset(self.folder)
        sales = load_sales(self.folder / "sales.csv")
        self.assertEqual(store_sales(self.db, sales), n)
        daily = daily_kpis(self.db)
        self.assertEqual(len(daily), 90)
        self.assertEqual(daily["orders"].sum(), n)
        self.assertEqual(daily["revenue"].sum(), sum(s.revenue for s in sales))
        self.assertEqual(
            daily_kpis(self.db, region="West").set_index("date").loc[
                "2026-02-10", "orders"], 3)
        self.assertEqual(
            daily_kpis(self.db, region="North").set_index("date").loc[
                "2026-02-25", "orders"], 80)
