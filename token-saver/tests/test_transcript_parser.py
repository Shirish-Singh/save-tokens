import json
import os
import tempfile
import unittest

from core.transcript_parser import find_transcript, parse_usage


def _write_jsonl(path, lines):
    with open(path, "w") as f:
        for obj in lines:
            f.write(json.dumps(obj) + "\n")


class TestParseUsage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, "session.jsonl")

    def test_missing_file_is_unavailable(self):
        r = parse_usage(os.path.join(self.tmp, "nope.jsonl"))
        self.assertFalse(r["available"])

    def test_sums_assistant_usage_only(self):
        _write_jsonl(self.path, [
            {"type": "user", "message": {"role": "user", "content": "hi"}},
            {"type": "assistant", "message": {
                "role": "assistant", "model": "claude-opus-4-8",
                "usage": {"input_tokens": 100, "output_tokens": 50,
                          "cache_read_input_tokens": 10,
                          "cache_creation_input_tokens": 20}}},
            {"type": "assistant", "message": {
                "role": "assistant", "model": "claude-opus-4-8",
                "usage": {"input_tokens": 200, "output_tokens": 80,
                          "cache_read_input_tokens": 0,
                          "cache_creation_input_tokens": 0}}},
        ])
        r = parse_usage(self.path)
        self.assertTrue(r["available"])
        self.assertEqual(r["input"], 300)
        self.assertEqual(r["output"], 130)
        self.assertEqual(r["cache_read"], 10)
        self.assertEqual(r["cache_creation"], 20)
        self.assertEqual(r["turns"], 2)
        self.assertEqual(r["model"], "claude-opus-4-8")

    def test_skips_corrupt_lines(self):
        with open(self.path, "w") as f:
            f.write("{bad json\n")
            f.write(json.dumps({"type": "assistant", "message": {
                "role": "assistant", "model": "m",
                "usage": {"input_tokens": 5, "output_tokens": 5}}}) + "\n")
        r = parse_usage(self.path)
        self.assertTrue(r["available"])
        self.assertEqual(r["input"], 5)

    def test_find_prefers_existing_hint(self):
        self.assertEqual(find_transcript(None, self.path) or "", "")
        _write_jsonl(self.path, [{"type": "user", "message": {}}])
        self.assertEqual(find_transcript(None, self.path), self.path)


if __name__ == "__main__":
    unittest.main()
