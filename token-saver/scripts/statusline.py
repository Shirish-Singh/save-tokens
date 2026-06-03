#!/usr/bin/env python3
"""Status-line renderer. Reads the status-line payload (JSON) from stdin,
which includes transcript_path and session_id. Prints one short line. Fails
silently (empty line) on any error so it never breaks the status bar.

Caches by (transcript path, file size, mode) so it does not re-parse the whole
transcript on every render (spec section 13.4)."""

import json
import os
import sys
import tempfile

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PLUGIN_ROOT)

from core.state import load_state, home_dir  # noqa: E402
from core.meter import build_report  # noqa: E402

CACHE_NAME = "statusline-cache.json"


def _cache_path():
    return os.path.join(home_dir(), CACHE_NAME)


def _load_cache():
    try:
        with open(_cache_path()) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError, ValueError):
        return {}


def _save_cache(obj):
    try:
        d = home_dir()
        os.makedirs(d, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=d)
        with os.fdopen(fd, "w") as f:
            json.dump(obj, f)
        os.replace(tmp, _cache_path())
    except OSError:
        if "tmp" in dir() and os.path.exists(tmp):
            os.remove(tmp)


def _fmt_k(n):
    return f"{n / 1000:.1f}k" if n >= 1000 else str(n)


def _render(report, mode):
    if not report.get("available"):
        return f"\U0001F4B0 TS: -- | {mode}"
    saved = report["savings"]["saved_output_tokens"]
    return (f"\U0001F4B0 TS: ~{_fmt_k(saved)} saved | "
            f"${report['saved_usd']:.2f} | {mode}")


def main():
    try:
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else {}
    except (json.JSONDecodeError, ValueError):
        data = {}

    state = load_state()
    mode = "ON" if state.get("enabled") else "OFF"
    path = data.get("transcript_path")
    try:
        size = os.path.getsize(path) if path and os.path.isfile(path) else -1
    except OSError:
        size = -1

    cache = _load_cache()
    if (size >= 0 and cache.get("path") == path
            and cache.get("size") == size and cache.get("mode") == mode):
        print(cache["line"])
        return

    try:
        report = build_report(PLUGIN_ROOT, state,
                              session_id=data.get("session_id"),
                              hint_path=path)
        line = _render(report, mode)
    except Exception:
        print("")
        return

    _save_cache({"path": path, "size": size, "mode": mode, "line": line})
    print(line)


if __name__ == "__main__":
    main()
