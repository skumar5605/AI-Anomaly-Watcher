"""Optional Streamlit integration tests; install the dashboard extra to run."""
from datetime import date
from importlib.util import find_spec
from pathlib import Path
import unittest


@unittest.skipUnless(find_spec("streamlit") and find_spec("plotly"), "Install the dashboard extra")
class DashboardAppTests(unittest.TestCase):
    def setUp(self):
        from streamlit.testing.v1 import AppTest
        self.app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=20).run()

    def test_default_view(self):
        self.assertFalse(self.app.exception)
        values = {item.label: item.value for item in self.app.metric}
        self.assertEqual(values["Orders"], "8,130")
        self.assertEqual(values["Revenue"], "₹32,569,973")
        self.assertEqual(len(self.app.get("plotly_chart")), 1)
        self.assertEqual(len(self.app.dataframe), 1)

    def test_region_date_metric_and_severity_filters(self):
        self.assertFalse(self.app.exception)
        region = next(item for item in self.app.selectbox if item.label == "Region")
        region.select("West").run()
        self.assertFalse(self.app.exception)
        day = date(2026, 2, 10)
        self.app.date_input[0].set_value((day, day)).run()
        self.assertFalse(self.app.exception)
        values = {item.label: item.value for item in self.app.metric}
        self.assertEqual(values["Orders"], "3")
        metric = next(item for item in self.app.selectbox if item.label == "Trend metric")
        metric.select("orders").run()
        self.assertFalse(self.app.exception)
        self.assertIn("Orders trend", [item.value for item in self.app.subheader])
        self.app.multiselect[0].set_value([]).run()
        self.assertFalse(self.app.exception)
        self.assertIn("No flagged signals match the current filters.", [item.value for item in self.app.success])


if __name__ == "__main__":
    unittest.main()
