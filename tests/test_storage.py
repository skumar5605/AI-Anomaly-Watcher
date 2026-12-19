import unittest
import sqlite3
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import date
from dataclasses import replace
from kpi_watcher.ingestion import Sale
from kpi_watcher.storage import store_sales


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.folder = TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / 'sales.db'
        self.sale = Sale('A', date(2026, 1, 1), 'West', 'Grocery', 2, 250, 500)

    def count(self):
        with sqlite3.connect(self.path) as conn:
            return conn.execute('SELECT COUNT(*) FROM sales').fetchone()[0]

    def test_insert_and_replay(self):
        self.assertEqual(store_sales(self.path, [self.sale]), 1)
        self.assertEqual(store_sales(self.path, [self.sale]), 0)
        self.assertEqual(self.count(), 1)

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            store_sales(self.path, [self.sale, self.sale])

    def test_revenue(self):
        with self.assertRaises(ValueError):
            store_sales(self.path, [replace(self.sale, revenue=1)])

    def test_conflict_rolls_back(self):
        store_sales(self.path, [self.sale])
        with self.assertRaisesRegex(ValueError, 'Conflicting'):
            store_sales(self.path, [replace(self.sale, order_id='B'), replace(self.sale, region='East')])
        self.assertEqual(self.count(), 1)

    def test_empty(self):
        with self.assertRaises(ValueError):
            store_sales(self.path, [])
