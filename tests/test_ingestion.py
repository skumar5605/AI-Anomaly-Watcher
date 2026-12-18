import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import date
from kpi_watcher.ingestion import load_sales

HEADER = 'order_id,date,region,category,quantity,unit_price,revenue\n'
ROW = 'A,2026-01-01,West,Grocery,2,250,500\n'

class IngestionTests(unittest.TestCase):
    def load(self, content):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'sales.csv'
            path.write_text(content, encoding='utf-8')
            return load_sales(path)

    def test_valid(self):
        row, = self.load(HEADER + ROW)
        self.assertEqual((row.date, row.quantity, row.revenue), (date(2026,1,1), 2, 500))

    def test_bad_header(self):
        for header in ('date,region\n', HEADER.replace('revenue','quantity')):
            with self.subTest(header=header), self.assertRaises(ValueError):
                self.load(header + ROW)

    def test_invalid_rows(self):
        for row in (ROW.replace('2026-01-01','2026-02-30'), ROW.replace('2026-01-01','20260101'), ROW.replace(',2,',',-2,'), ROW.replace(',2,',',0,'), ROW.replace(',250,',',2.5,'), ROW.replace('West',''), ROW.rstrip() + ',extra\n', 'A,2026-01-01\n', '"unclosed\n'):
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, 'CSV line'):
                self.load(HEADER + row)

    def test_empty(self):
        with self.assertRaises(ValueError):
            self.load(HEADER)
