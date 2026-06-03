import json
import os
import tempfile
import unittest

from core import meter
from core.state import DEFAULT_STATE


class TestMeter(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        # Isolate: ensure load_config does not pick up a real user config.
        os.environ["TOKEN_SAVER_HOME"] = self.tmp
        self.plugin_root = os.path.dirname(os.path.dirname(__file__))
        self.transcript = os.path.join(self.tmp, "s.jsonl")
        with open(self.transcript, "w") as f:
            f.write(json.dumps({"type": "assistant", "message": {
                "role": "assistant", "model": "claude-opus-4-8",
                "usage": {"input_tokens": 1000, "output_tokens": 1000,
                          "cache_read_input_tokens": 0,
                          "cache_creation_input_tokens": 0}}}) + "\n")

    def tearDown(self):
        os.environ.pop("TOKEN_SAVER_HOME", None)

    def test_unavailable_when_no_transcript(self):
        state = dict(DEFAULT_STATE)
        r = meter.build_report(self.plugin_root, state, session_id="missing",
                               hint_path=None)
        self.assertFalse(r["available"])

    def test_report_has_measured_and_modeled(self):
        state = dict(DEFAULT_STATE)
        r = meter.build_report(self.plugin_root, state,
                               hint_path=self.transcript)
        self.assertTrue(r["available"])
        self.assertEqual(r["totals"]["output"], 1000)
        self.assertGreater(r["cost_usd"], 0)
        self.assertIn("saved_output_tokens", r["savings"])
        self.assertGreaterEqual(r["saved_usd"], 0)


if __name__ == "__main__":
    unittest.main()
