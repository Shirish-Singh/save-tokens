"""Locate and parse the session transcript JSONL.

Real schema (verified): each line is a JSON object; assistant turns have
obj["message"]["role"] == "assistant" with obj["message"]["usage"] containing
input_tokens / output_tokens / cache_read_input_tokens /
cache_creation_input_tokens, and obj["message"]["model"]."""

import glob
import json
import os


def find_transcript(session_id=None, hint_path=None):
    if hint_path and os.path.isfile(hint_path):
        return hint_path
    if session_id:
        pattern = os.path.join(
            os.path.expanduser("~"), ".claude", "projects", "*",
            session_id + ".jsonl")
        matches = glob.glob(pattern)
        if matches:
            return sorted(matches)[0]  # deterministic if multiple ever match
    return None


def parse_usage(path):
    result = {"available": False, "input": 0, "output": 0,
              "cache_creation": 0, "cache_read": 0, "model": None, "turns": 0}
    if not path or not os.path.isfile(path):
        return result
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except (json.JSONDecodeError, ValueError):
                    continue
                msg = obj.get("message")
                if not isinstance(msg, dict) or msg.get("role") != "assistant":
                    continue
                usage = msg.get("usage")
                if not isinstance(usage, dict):
                    continue
                result["available"] = True
                result["turns"] += 1
                result["input"] += usage.get("input_tokens") or 0
                result["output"] += usage.get("output_tokens") or 0
                result["cache_creation"] += usage.get("cache_creation_input_tokens") or 0
                result["cache_read"] += usage.get("cache_read_input_tokens") or 0
                if msg.get("model"):
                    # last-seen model wins (sessions rarely switch models;
                    # cost uses this model's pricing for all tokens).
                    result["model"] = msg.get("model")
    except OSError:
        return result
    return result
