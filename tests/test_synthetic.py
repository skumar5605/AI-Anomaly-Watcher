import csv
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from kpi_watcher.synthetic import generate, write_dataset, FIELDS


class SyntheticTests(unittest.TestCase):
    def test_reproducible(self):
        self.assertEqual(generate(), generate())
        self.assertNotEqual(generate(1), generate(2))

    def test_integrity(self):
        rows, _ = generate()
        self.assertEqual(len(rows), len({r[0] for r in rows}))
        self.assertEqual(len({r[1] for r in rows}), 90)
        self.assertTrue(all(r[4] > 0 and r[5] > 0 and r[6] == r[4]*r[5] for r in rows))

    def test_injected_events(self):
        rows, truth = generate()
        counts = Counter((r[1], r[2]) for r in rows)
        self.assertEqual(len(truth), 2)
        self.assertEqual(counts[truth[0][:2]], 3)
        self.assertEqual(counts[truth[1][:2]], 80)

    def test_csv(self):
        with tempfile.TemporaryDirectory() as folder:
            n = write_dataset(folder)
            with (Path(folder)/'sales.csv').open() as f:
                reader = csv.DictReader(f)
                self.assertEqual(tuple(reader.fieldnames), FIELDS)
                self.assertEqual(len(list(reader)), n)
            with (Path(folder)/'anomaly_truth.csv').open() as f:
                self.assertEqual(len(list(csv.DictReader(f))), 2)

    def test_short_range(self):
        with self.assertRaises(ValueError):
            generate(days=59)
