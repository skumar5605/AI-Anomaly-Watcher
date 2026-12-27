import unittest
from unittest.mock import patch, MagicMock
import json
from kpi_watcher.llm import explain_with_llm, ollama_selector
from kpi_watcher.explanations import explain_anomaly


class LLMTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(date="2026-02-10", metric="orders", actual=3,
                        baseline_mean=23, delta=-20, history_days=28,
                        z_score=-5, status="drop", severity="high")

    def test_offline_default(self):
        with patch("kpi_watcher.llm.urlopen") as network:
            result = explain_with_llm(self.row)
            network.assert_not_called()
        self.assertEqual(result["source"], "offline")
        self.assertEqual(result["explanation"], explain_anomaly(self.row))

    def test_valid_selection(self):
        result = explain_with_llm(self.row, selector=lambda _: '{"style":"detail"}')
        self.assertEqual(result["source"], "llm_style")
        self.assertEqual(result["heading"], "KPI evidence")
        self.assertEqual(result["explanation"], explain_anomaly(self.row))

    def test_invalid_outputs(self):
        for raw in ("bad", "[]", '{"style":"fake"}', '{"style":[]}',
                    '{"style":"brief","claim":"invented"}', "x"*1025):
            with self.subTest(raw=raw):
                self.assertEqual(explain_with_llm(self.row, selector=lambda _: raw),
                                 explain_with_llm(self.row))

    def test_failure(self):
        def fail(_):
            raise TimeoutError("private details")
        self.assertEqual(explain_with_llm(self.row, selector=fail),
                         explain_with_llm(self.row))

    def test_local_adapter(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(
            {"response": '{"style":"review"}'}).encode()
        with patch("kpi_watcher.llm.urlopen", return_value=response) as network:
            result = explain_with_llm(self.row, selector=ollama_selector("local-model"))
        self.assertEqual(result["heading"], "Review recommended")
        self.assertEqual(network.call_args.args[0].full_url,
                         "http://127.0.0.1:11434/api/generate")
        self.assertEqual(network.call_args.kwargs["timeout"], 10)
