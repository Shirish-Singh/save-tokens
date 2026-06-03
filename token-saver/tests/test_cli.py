import os
import subprocess
import sys
import tempfile
import unittest

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = os.path.join(PLUGIN_ROOT, "scripts", "token_saver.py")


def run(action, home):
    env = dict(os.environ)
    env["TOKEN_SAVER_HOME"] = home
    return subprocess.run([sys.executable, CLI, action],
                          capture_output=True, text=True, env=env)


class TestCli(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()

    def test_on_then_off_toggles_state(self):
        out_on = run("on", self.home)
        self.assertEqual(out_on.returncode, 0)
        self.assertIn("ON", out_on.stdout)
        import json
        with open(os.path.join(self.home, "state.json")) as f:
            self.assertTrue(json.load(f)["enabled"])
        out_off = run("off", self.home)
        self.assertIn("OFF", out_off.stdout)
        with open(os.path.join(self.home, "state.json")) as f:
            self.assertFalse(json.load(f)["enabled"])

    def test_report_handles_no_transcript_gracefully(self):
        out = run("report", self.home)
        self.assertEqual(out.returncode, 0)
        self.assertIn("unavailable", out.stdout.lower())

    def test_config_prints_statusline_snippet(self):
        out = run("config", self.home)
        self.assertIn("statusLine", out.stdout)


if __name__ == "__main__":
    unittest.main()
