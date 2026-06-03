import json
import os
import subprocess
import sys
import tempfile
import unittest

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(PLUGIN_ROOT, "hooks", "inject.py")


def run_hook(payload, home):
    env = dict(os.environ)
    env["TOKEN_SAVER_HOME"] = home
    return subprocess.run([sys.executable, HOOK], input=json.dumps(payload),
                          capture_output=True, text=True, env=env)


class TestInject(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()

    def test_disabled_produces_no_output(self):
        out = run_hook({"prompt": "hi", "transcript_path": "/tmp/x.jsonl",
                        "session_id": "abc"}, self.home)
        self.assertEqual(out.returncode, 0)
        self.assertEqual(out.stdout.strip(), "")

    def test_persists_transcript_path_even_when_disabled(self):
        run_hook({"prompt": "hi", "transcript_path": "/tmp/x.jsonl",
                  "session_id": "abc"}, self.home)
        with open(os.path.join(self.home, "state.json")) as f:
            state = json.load(f)
        self.assertEqual(state["last_transcript_path"], "/tmp/x.jsonl")
        self.assertEqual(state["last_session_id"], "abc")

    def test_enabled_prints_directive(self):
        with open(os.path.join(self.home, "state.json"), "w") as f:
            json.dump({"enabled": True}, f)
        out = run_hook({"prompt": "hi"}, self.home)
        self.assertIn("economy mode", out.stdout)
        self.assertIn("Correctness > Completeness > Conciseness", out.stdout)

    def test_empty_stdin_does_not_crash(self):
        env = dict(os.environ)
        env["TOKEN_SAVER_HOME"] = self.home
        out = subprocess.run([sys.executable, HOOK], input="",
                             capture_output=True, text=True, env=env)
        self.assertEqual(out.returncode, 0)

    def test_turns_active_increments_and_resets_per_session(self):
        with open(os.path.join(self.home, "state.json"), "w") as f:
            json.dump({"enabled": True, "last_session_id": "s1",
                       "turns_active": 0}, f)
        run_hook({"prompt": "a", "session_id": "s1"}, self.home)
        run_hook({"prompt": "b", "session_id": "s1"}, self.home)
        with open(os.path.join(self.home, "state.json")) as f:
            self.assertEqual(json.load(f)["turns_active"], 2)
        # New session resets the counter (then increments once for this turn).
        run_hook({"prompt": "c", "session_id": "s2"}, self.home)
        with open(os.path.join(self.home, "state.json")) as f:
            self.assertEqual(json.load(f)["turns_active"], 1)


if __name__ == "__main__":
    unittest.main()
