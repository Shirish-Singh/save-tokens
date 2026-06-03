import json
import os
import subprocess
import sys
import tempfile
import unittest

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SL = os.path.join(PLUGIN_ROOT, "scripts", "statusline.py")


def run_sl(payload, home):
    env = dict(os.environ)
    env["TOKEN_SAVER_HOME"] = home
    return subprocess.run([sys.executable, SL], input=json.dumps(payload),
                          capture_output=True, text=True, env=env)


class TestStatusline(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.transcript = os.path.join(self.home, "s.jsonl")
        with open(self.transcript, "w") as f:
            f.write(json.dumps({"type": "assistant", "message": {
                "role": "assistant", "model": "claude-opus-4-8",
                "usage": {"input_tokens": 1000, "output_tokens": 2000,
                          "cache_read_input_tokens": 0,
                          "cache_creation_input_tokens": 0}}}) + "\n")

    def test_renders_counter_with_transcript(self):
        out = run_sl({"transcript_path": self.transcript,
                      "session_id": "abc"}, self.home)
        self.assertEqual(out.returncode, 0)
        self.assertIn("TS:", out.stdout)
        self.assertIn("OFF", out.stdout)

    def test_no_transcript_is_safe(self):
        out = run_sl({}, self.home)
        self.assertEqual(out.returncode, 0)
        self.assertNotIn("Traceback", out.stderr)


if __name__ == "__main__":
    unittest.main()
