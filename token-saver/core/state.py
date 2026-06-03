"""Global state + config loading for token-saver.

State lives at ~/.claude/token-saver/state.json (override base dir with the
TOKEN_SAVER_HOME env var, used by tests). Writes are atomic; reads tolerate a
missing or corrupt file by returning defaults."""

import json
import os
import tempfile

STATE_FILENAME = "state.json"

DEFAULT_STATE = {
    "enabled": False,
    "footer": False,
    "turns_active": 0,
    "verbosity_rate": 0.2,
    "directive_strength": "medium",
    "last_transcript_path": None,
    "last_session_id": None,
}


def home_dir():
    base = os.environ.get("TOKEN_SAVER_HOME")
    if base:
        return base
    return os.path.join(os.path.expanduser("~"), ".claude", "token-saver")


def state_path():
    return os.path.join(home_dir(), STATE_FILENAME)


def load_state():
    try:
        with open(state_path()) as f:
            data = json.load(f)
        merged = dict(DEFAULT_STATE)
        merged.update({k: v for k, v in data.items() if k in DEFAULT_STATE})
        return merged
    except (FileNotFoundError, json.JSONDecodeError, OSError, ValueError):
        return dict(DEFAULT_STATE)


def save_state(state):
    home = home_dir()
    os.makedirs(home, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=home)
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(state, f, indent=2)
        os.replace(tmp, state_path())
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def load_config(plugin_root):
    """User config (~/.claude/token-saver/config.json) wins, else bundled."""
    candidates = [
        os.path.join(home_dir(), "config.json"),
        os.path.join(plugin_root, "config.json"),
    ]
    for path in candidates:
        try:
            with open(path) as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError, OSError, ValueError):
            continue
    return {}
