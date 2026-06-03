import os
import tempfile
import unittest

from core import state


class TestState(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.environ["TOKEN_SAVER_HOME"] = self.tmp

    def tearDown(self):
        os.environ.pop("TOKEN_SAVER_HOME", None)

    def test_load_missing_returns_defaults(self):
        s = state.load_state()
        self.assertFalse(s["enabled"])
        self.assertEqual(s["verbosity_rate"], 0.2)
        self.assertIsNone(s["last_transcript_path"])

    def test_save_then_load_roundtrip(self):
        s = state.load_state()
        s["enabled"] = True
        s["last_transcript_path"] = "/tmp/x.jsonl"
        state.save_state(s)
        again = state.load_state()
        self.assertTrue(again["enabled"])
        self.assertEqual(again["last_transcript_path"], "/tmp/x.jsonl")

    def test_corrupt_state_falls_back(self):
        with open(state.state_path(), "w") as f:
            f.write("{not json")
        s = state.load_state()
        self.assertFalse(s["enabled"])

    def test_unknown_keys_dropped(self):
        os.makedirs(self.tmp, exist_ok=True)
        with open(state.state_path(), "w") as f:
            f.write('{"enabled": true, "bogus": 1}')
        s = state.load_state()
        self.assertTrue(s["enabled"])
        self.assertNotIn("bogus", s)

    def test_load_config_prefers_bundled_when_no_user(self):
        cfg = state.load_config(os.path.dirname(os.path.dirname(__file__)))
        self.assertIn("default", cfg.get("pricing", {}))


if __name__ == "__main__":
    unittest.main()
