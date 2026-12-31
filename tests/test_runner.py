import contextlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from kpi_watcher.runner import main, run_monitor
from kpi_watcher.synthetic import write_dataset


class RunnerTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        write_dataset(self.path)
        self.csv = self.path / "sales.csv"
        self.outbox = self.path / "alerts.db"

    def run_snapshot(self, **kwargs):
        return run_monitor(self.csv, self.outbox, dataset_id="test", **kwargs)

    def test_preview_and_replay(self):
        preview = self.run_snapshot()
        self.assertEqual(preview["eligible"], 5)
        self.assertEqual(preview["scopes"], 5)
        self.assertFalse(self.outbox.exists())
        first = self.run_snapshot(dry_run=False)
        second = self.run_snapshot(dry_run=False)
        self.assertEqual(first["new_count"], 5)
        self.assertEqual(second["new_count"], 0)
        self.assertEqual(second["duplicate_count"], 5)

    def test_since_preserves_history(self):
        full = self.run_snapshot()["alerts"]
        recent = self.run_snapshot(since="2026-02-25")["alerts"]
        self.assertEqual(recent, [a for a in full if a["date"] >= "2026-02-25"])
        self.assertTrue(any(a["region"] == "North" and a["metric"] == "orders" for a in recent))

    def test_invalid_input_no_outbox(self):
        self.csv.write_text("bad,header\n1,2\n")
        with self.assertRaises(ValueError):
            self.run_snapshot(dry_run=False)
        self.assertFalse(self.outbox.exists())

    def test_demo_cli(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main(["--demo", "--outbox", str(self.outbox)]), 0)
        self.assertEqual(json.loads(output.getvalue())["new_count"], 5)
        self.assertFalse(self.outbox.exists())

    def test_csv_requires_namespace(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            main(["--csv", str(self.csv)])


    def test_cli_invalid_input_has_clear_error_and_no_outbox(self):
        self.csv.write_text("bad,header\n1,2\n")
        stderr, stdout = io.StringIO(), io.StringIO()
        with contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(stdout):
            with self.assertRaises(SystemExit) as failure:
                main(["--csv", str(self.csv), "--dataset-id", "test",
                      "--record", "--outbox", str(self.outbox)])
        self.assertEqual(failure.exception.code, 2)
        self.assertIn("Monitoring failed:", stderr.getvalue())
        self.assertEqual(stdout.getvalue(), "")
        self.assertFalse(self.outbox.exists())

    def test_noncanonical_since_date_rejected(self):
        with self.assertRaises(ValueError):
            self.run_snapshot(since="20260225", dry_run=False)
        self.assertFalse(self.outbox.exists())

    def test_same_path_rejected_without_overwriting_source(self):
        before = self.csv.read_bytes()
        with self.assertRaises(ValueError):
            run_monitor(self.csv, self.csv, dataset_id="test", dry_run=False)
        self.assertEqual(self.csv.read_bytes(), before)
