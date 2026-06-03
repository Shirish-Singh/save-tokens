#!/usr/bin/env python3
"""UserPromptSubmit hook.

Reads the hook payload from stdin. Always persists transcript_path/session_id
into state (so the CLI/statusline can find the transcript later). When enabled,
prints the economy directive to stdout, which Claude Code adds to context for
this turn. Never blocks. Degrades gracefully on missing fields / empty stdin."""

import json
import os
import sys

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PLUGIN_ROOT)

from core.state import load_state, save_state  # noqa: E402
from core.directive import DIRECTIVE_TEMPLATE  # noqa: E402


def main():
    raw = sys.stdin.read()
    try:
        data = json.loads(raw) if raw.strip() else {}
    except (json.JSONDecodeError, ValueError):
        data = {}

    state = load_state()

    transcript = data.get("transcript_path")
    session_id = data.get("session_id")
    changed = False
    if transcript and transcript != state.get("last_transcript_path"):
        state["last_transcript_path"] = transcript
        changed = True
    if session_id and session_id != state.get("last_session_id"):
        state["last_session_id"] = session_id
        state["turns_active"] = 0  # new session: reset active-turn counter
        changed = True

    if state.get("enabled"):
        state["turns_active"] = state.get("turns_active", 0) + 1
        changed = True

    if changed:
        try:
            save_state(state)
        except OSError:
            pass

    if state.get("enabled"):
        print(DIRECTIVE_TEMPLATE)
    sys.exit(0)


if __name__ == "__main__":
    main()
