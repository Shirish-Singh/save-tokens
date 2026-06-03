# token-saver Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a user-toggleable Claude Code plugin (`token-saver`) that, while enabled, injects a token-economy directive via a `UserPromptSubmit` hook and reports measured session usage plus a clearly-labeled modeled savings estimate.

**Architecture:** A `UserPromptSubmit` hook (`inject.py`) persists the session's transcript path into a global state file and, when enabled, prints a short economy directive into context. A dependency-free Python `core/` package parses the session transcript (real `usage` schema) for authoritative numbers and computes a bounded savings estimate. A thin slash command (`/save-tokens`) drives a CLI (`token_saver.py`) for on/off/report/summary/config; an optional `statusline.py` renders a live counter. A separate opt-in `compress-prompt` skill handles confirm-first prompt shrinking.

**Tech Stack:** Python 3 standard library only (no third-party deps), `unittest` for tests, Claude Code plugin format (`.claude-plugin/plugin.json`, `hooks/hooks.json`, `commands/*.md`, `skills/*/SKILL.md`).

**Spec:** `docs/superpowers/specs/2026-06-03-token-saver-design.md` (v2.1)

**Conventions for every test command below:** run from the repo root; tests use stdlib `unittest` discovery with the plugin dir as the import root, so no `cd` is needed:
```
python3 -m unittest discover -s token-saver -t token-saver -p "<file>.py" -v
```
State is redirected during tests via the `TOKEN_SAVER_HOME` environment variable so no real `~/.claude` files are touched.

---

## Task 1: Plugin scaffold

**Files:**
- Create: `token-saver/.claude-plugin/plugin.json`
- Create: `token-saver/config.json`
- Create: `token-saver/core/__init__.py` (empty)
- Create: `token-saver/tests/__init__.py` (empty)

- [ ] **Step 1: Create the manifest**

`token-saver/.claude-plugin/plugin.json`:
```json
{
  "name": "token-saver",
  "description": "User-toggleable token-economy plugin: injects a concise-output directive while enabled and reports measured usage plus a modeled savings estimate.",
  "version": "0.1.0",
  "author": { "name": "Shirish" },
  "license": "MIT",
  "keywords": ["tokens", "cost", "efficiency", "hooks"]
}
```

- [ ] **Step 2: Create the config (pricing + assumptions)**

`token-saver/config.json`:
```json
{
  "pricing": {
    "claude-opus-4-8": { "input": 15, "output": 75, "cache_read": 1.5, "cache_write": 18.75 },
    "claude-sonnet-4-6": { "input": 3, "output": 15, "cache_read": 0.3, "cache_write": 3.75 },
    "claude-haiku-4-5-20251001": { "input": 1, "output": 5, "cache_read": 0.1, "cache_write": 1.25 },
    "default": { "input": 15, "output": 75, "cache_read": 1.5, "cache_write": 18.75 }
  },
  "verbosity_rate": 0.2,
  "rate_cap": 0.35
}
```
> Pricing is editable; verify against current Anthropic pricing before relying on dollar figures.

- [ ] **Step 3: Create empty package markers**

Create `token-saver/core/__init__.py` and `token-saver/tests/__init__.py` as empty files.

- [ ] **Step 4: Verify JSON validity**

Run:
```
python3 -c "import json,glob; [json.load(open(f)) for f in glob.glob('token-saver/**/*.json', recursive=True)]; print('JSON OK')"
```
Expected: `JSON OK`

- [ ] **Step 5: Commit**

```bash
git add token-saver/.claude-plugin/plugin.json token-saver/config.json token-saver/core/__init__.py token-saver/tests/__init__.py
git commit -m "feat(token-saver): scaffold plugin manifest, config, package markers"
```

---

## Task 2: Token estimator helper (`core/tokens.py`)

**Files:**
- Create: `token-saver/core/tokens.py`
- Test: `token-saver/tests/test_tokens.py`

- [ ] **Step 1: Write the failing test**

`token-saver/tests/test_tokens.py`:
```python
import unittest
from core.tokens import estimate_tokens


class TestEstimateTokens(unittest.TestCase):
    def test_empty_is_zero(self):
        self.assertEqual(estimate_tokens(""), 0)
        self.assertEqual(estimate_tokens(None), 0)

    def test_roughly_quarter_of_chars(self):
        # 40 chars -> ~10 tokens
        self.assertEqual(estimate_tokens("x" * 40), 10)

    def test_minimum_one_for_nonempty(self):
        self.assertEqual(estimate_tokens("ab"), 1)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m unittest discover -s token-saver -t token-saver -p "test_tokens.py" -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'core.tokens'`

- [ ] **Step 3: Write minimal implementation**

`token-saver/core/tokens.py`:
```python
"""Dependency-free, deterministic token estimate (~4 chars/token)."""


def estimate_tokens(text):
    if not text:
        return 0
    return max(1, round(len(text) / 4))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m unittest discover -s token-saver -t token-saver -p "test_tokens.py" -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add token-saver/core/tokens.py token-saver/tests/test_tokens.py
git commit -m "feat(token-saver): add deterministic token estimate helper"
```

---

## Task 3: Economy directive constant (`core/directive.py`)

**Files:**
- Create: `token-saver/core/directive.py`
- Test: `token-saver/tests/test_directive.py`

- [ ] **Step 1: Write the failing test**

`token-saver/tests/test_directive.py`:
```python
import unittest
from core.directive import DIRECTIVE_TEMPLATE


class TestDirective(unittest.TestCase):
    def test_has_priority_ordering(self):
        self.assertIn("Correctness > Completeness > Conciseness", DIRECTIVE_TEMPLATE)

    def test_has_error_carveout(self):
        self.assertIn("error", DIRECTIVE_TEMPLATE.lower())

    def test_is_short(self):
        # Keep it small; it is injected every enabled turn.
        self.assertLess(len(DIRECTIVE_TEMPLATE), 800)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m unittest discover -s token-saver -t token-saver -p "test_directive.py" -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'core.directive'`

- [ ] **Step 3: Write minimal implementation**

`token-saver/core/directive.py`:
```python
"""The fixed economy-mode directive injected by the hook while enabled.

Kept in one place so the hook injects exactly what the estimator counts as
overhead (see core/estimator.py and core/meter.py)."""

DIRECTIVE_TEMPLATE = """[token-saver: economy mode]
Constraints:
- Be concise but complete.
- Do not omit required steps or correctness-critical details.
- Avoid repetition and unnecessary explanation.
- Prefer structured formatting when it aids clarity.
- Do not echo tool outputs unless explicitly requested; summarize large outputs to their key sections — EXCEPT when investigating an error/failure, where full output (stack traces, error text) must be preserved.
Priority: Correctness > Completeness > Conciseness"""
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m unittest discover -s token-saver -t token-saver -p "test_directive.py" -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add token-saver/core/directive.py token-saver/tests/test_directive.py
git commit -m "feat(token-saver): add fixed economy-mode directive template"
```

---

## Task 4: State + config loader (`core/state.py`)

**Files:**
- Create: `token-saver/core/state.py`
- Test: `token-saver/tests/test_state.py`

- [ ] **Step 1: Write the failing test**

`token-saver/tests/test_state.py`:
```python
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
        # repo plugin root has config.json with pricing.default
        self.assertIn("default", cfg.get("pricing", {}))


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m unittest discover -s token-saver -t token-saver -p "test_state.py" -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'core.state'`

- [ ] **Step 3: Write minimal implementation**

`token-saver/core/state.py`:
```python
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m unittest discover -s token-saver -t token-saver -p "test_state.py" -v`
Expected: PASS (5 tests)

- [ ] **Step 5: Commit**

```bash
git add token-saver/core/state.py token-saver/tests/test_state.py
git commit -m "feat(token-saver): add atomic state + config loader"
```

---

## Task 5: Transcript discovery + usage parser (`core/transcript_parser.py`)

**Files:**
- Create: `token-saver/core/transcript_parser.py`
- Test: `token-saver/tests/test_transcript_parser.py`

- [ ] **Step 1: Write the failing test**

`token-saver/tests/test_transcript_parser.py`:
```python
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
        self.assertEqual(find_transcript(None, self.path) or "", "")  # missing file
        _write_jsonl(self.path, [{"type": "user", "message": {}}])
        self.assertEqual(find_transcript(None, self.path), self.path)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m unittest discover -s token-saver -t token-saver -p "test_transcript_parser.py" -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'core.transcript_parser'`

- [ ] **Step 3: Write minimal implementation**

`token-saver/core/transcript_parser.py`:
```python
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
            return matches[0]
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
                    result["model"] = msg.get("model")
    except OSError:
        return result
    return result
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m unittest discover -s token-saver -t token-saver -p "test_transcript_parser.py" -v`
Expected: PASS (4 tests)

- [ ] **Step 5: Commit**

```bash
git add token-saver/core/transcript_parser.py token-saver/tests/test_transcript_parser.py
git commit -m "feat(token-saver): add transcript discovery + usage parser"
```

---

## Task 6: Savings + cost math (`core/estimator.py`)

**Files:**
- Create: `token-saver/core/estimator.py`
- Test: `token-saver/tests/test_estimator.py`

- [ ] **Step 1: Write the failing test**

`token-saver/tests/test_estimator.py`:
```python
import unittest

from core.estimator import effective_rate, cost, estimate_savings


class TestEstimator(unittest.TestCase):
    def test_rate_is_clamped(self):
        self.assertEqual(effective_rate(0.9, cap=0.35), 0.35)
        self.assertEqual(effective_rate(0.2, cap=0.35), 0.2)
        self.assertEqual(effective_rate("bad", cap=0.35), 0.2)

    def test_cost_uses_model_pricing(self):
        totals = {"input": 1_000_000, "output": 0, "cache_read": 0,
                  "cache_creation": 0, "model": "m"}
        pricing = {"m": {"input": 15, "output": 75, "cache_read": 1.5,
                         "cache_write": 18.75}}
        self.assertAlmostEqual(cost(totals, pricing), 15.0)

    def test_cost_falls_back_to_default(self):
        totals = {"input": 0, "output": 1_000_000, "cache_read": 0,
                  "cache_creation": 0, "model": "unknown"}
        pricing = {"default": {"input": 15, "output": 75, "cache_read": 1.5,
                               "cache_write": 18.75}}
        self.assertAlmostEqual(cost(totals, pricing), 75.0)

    def test_savings_subtracts_overhead_and_floors_at_zero(self):
        totals = {"output": 1000}
        # rate 0.2 -> raw = 1000 * (0.2/0.8) = 250; overhead 2*100=200 -> 50
        sv = estimate_savings(totals, turns_active=2, verbosity_rate=0.2,
                              directive_tokens=100, cap=0.35)
        self.assertEqual(sv["saved_output_tokens"], 50)
        self.assertEqual(sv["directive_overhead_tokens"], 200)
        self.assertEqual(sv["rate"], 0.2)

    def test_savings_never_negative(self):
        sv = estimate_savings({"output": 10}, turns_active=100,
                              verbosity_rate=0.2, directive_tokens=100)
        self.assertEqual(sv["saved_output_tokens"], 0)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m unittest discover -s token-saver -t token-saver -p "test_estimator.py" -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'core.estimator'`

- [ ] **Step 3: Write minimal implementation**

`token-saver/core/estimator.py`:
```python
"""Cost (measured) and savings (modeled, bounded) math.

Savings is a counterfactual model, never a measurement:
    raw = output * (rate / (1 - rate))   # tokens an "un-terse" run would add
    saved = max(0, raw - directive_overhead)
Rate is user-configurable but hard-clamped to <= cap (default 0.35)."""


def effective_rate(verbosity_rate, cap=0.35):
    try:
        r = float(verbosity_rate)
    except (TypeError, ValueError):
        r = 0.2
    return max(0.0, min(r, cap))


def cost(totals, pricing):
    model = totals.get("model")
    p = pricing.get(model) or pricing.get("default") or {}
    return (
        (totals.get("input", 0) or 0) * p.get("input", 0)
        + (totals.get("output", 0) or 0) * p.get("output", 0)
        + (totals.get("cache_read", 0) or 0) * p.get("cache_read", 0)
        + (totals.get("cache_creation", 0) or 0) * p.get("cache_write", 0)
    ) / 1_000_000


def estimate_savings(totals, turns_active, verbosity_rate, directive_tokens,
                     cap=0.35):
    rate = effective_rate(verbosity_rate, cap)
    output = totals.get("output", 0) or 0
    raw = output * (rate / (1 - rate)) if rate < 1 else 0
    overhead = (turns_active or 0) * (directive_tokens or 0)
    saved = max(0, round(raw - overhead))
    return {
        "saved_output_tokens": saved,
        "rate": rate,
        "directive_overhead_tokens": overhead,
        "gross_estimate": round(raw),
    }
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m unittest discover -s token-saver -t token-saver -p "test_estimator.py" -v`
Expected: PASS (5 tests)

- [ ] **Step 5: Commit**

```bash
git add token-saver/core/estimator.py token-saver/tests/test_estimator.py
git commit -m "feat(token-saver): add cost + bounded savings math"
```

---

## Task 7: Report orchestrator (`core/meter.py`)

**Files:**
- Create: `token-saver/core/meter.py`
- Test: `token-saver/tests/test_meter.py`

- [ ] **Step 1: Write the failing test**

`token-saver/tests/test_meter.py`:
```python
import json
import os
import tempfile
import unittest

from core import meter
from core.state import DEFAULT_STATE


class TestMeter(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.plugin_root = os.path.dirname(os.path.dirname(__file__))  # token-saver/
        self.transcript = os.path.join(self.tmp, "s.jsonl")
        with open(self.transcript, "w") as f:
            f.write(json.dumps({"type": "assistant", "message": {
                "role": "assistant", "model": "claude-opus-4-8",
                "usage": {"input_tokens": 1000, "output_tokens": 1000,
                          "cache_read_input_tokens": 0,
                          "cache_creation_input_tokens": 0}}}) + "\n")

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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m unittest discover -s token-saver -t token-saver -p "test_meter.py" -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'core.meter'`

- [ ] **Step 3: Write minimal implementation**

`token-saver/core/meter.py`:
```python
"""Build a report dict combining measured usage and modeled savings."""

from core.directive import DIRECTIVE_TEMPLATE
from core.estimator import cost, estimate_savings
from core.state import load_config
from core.tokens import estimate_tokens
from core.transcript_parser import find_transcript, parse_usage


def build_report(plugin_root, state, session_id=None, hint_path=None):
    config = load_config(plugin_root)
    pricing = config.get("pricing", {})
    cap = config.get("rate_cap", 0.35)

    hint = hint_path or state.get("last_transcript_path")
    sid = session_id or state.get("last_session_id")
    path = find_transcript(sid, hint)
    totals = parse_usage(path)
    if not totals["available"]:
        return {"available": False}

    directive_tokens = estimate_tokens(DIRECTIVE_TEMPLATE)
    savings = estimate_savings(totals, totals["turns"],
                               state.get("verbosity_rate", 0.2),
                               directive_tokens, cap)
    return {
        "available": True,
        "transcript": path,
        "totals": totals,
        "cost_usd": cost(totals, pricing),
        "savings": savings,
        "saved_usd": _saved_usd(savings, totals, pricing),
    }


def _saved_usd(savings, totals, pricing):
    model = totals.get("model")
    p = pricing.get(model) or pricing.get("default") or {}
    return savings["saved_output_tokens"] / 1_000_000 * p.get("output", 0)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m unittest discover -s token-saver -t token-saver -p "test_meter.py" -v`
Expected: PASS (2 tests)

- [ ] **Step 5: Commit**

```bash
git add token-saver/core/meter.py token-saver/tests/test_meter.py
git commit -m "feat(token-saver): add report orchestrator (measured + modeled)"
```

---

## Task 8: CLI (`scripts/token_saver.py`)

**Files:**
- Create: `token-saver/scripts/token_saver.py`
- Test: `token-saver/tests/test_cli.py`

- [ ] **Step 1: Write the failing test**

`token-saver/tests/test_cli.py`:
```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m unittest discover -s token-saver -t token-saver -p "test_cli.py" -v`
Expected: FAIL — CLI file does not exist (`No such file or directory`)

- [ ] **Step 3: Write minimal implementation**

`token-saver/scripts/token_saver.py`:
```python
#!/usr/bin/env python3
"""token-saver CLI: on | off | report | summary | config."""

import argparse
import os
import sys

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PLUGIN_ROOT)

from core.state import load_state, save_state  # noqa: E402
from core.meter import build_report  # noqa: E402


def _fmt_k(n):
    return f"{n / 1000:.1f}k" if n >= 1000 else str(n)


def _statusline_snippet():
    script = os.path.join(PLUGIN_ROOT, "scripts", "statusline.py")
    return (
        'To show a live counter, add this to your settings.json:\n'
        '  "statusLine": {\n'
        '    "type": "command",\n'
        f'    "command": "python3 \\"{script}\\""\n'
        '  }'
    )


def _summary_line(state):
    report = build_report(PLUGIN_ROOT, state)
    mode = "ON" if state.get("enabled") else "OFF"
    if not report.get("available"):
        return f"Session: usage unavailable | Mode: {mode}"
    totals = report["totals"]
    saved = report["savings"]["saved_output_tokens"]
    total = totals["input"] + totals["output"]
    return (f"Session: {_fmt_k(total)} tokens | Mode: {mode} | "
            f"Est. saved: ~{_fmt_k(saved)} (model-based)")


def cmd_on():
    state = load_state()
    state["enabled"] = True
    save_state(state)
    print("token-saver: economy mode ON")
    print()
    print(_statusline_snippet())


def cmd_off():
    state = load_state()
    state["enabled"] = False
    save_state(state)
    print("token-saver: economy mode OFF")
    print(_summary_line(state))


def cmd_summary():
    print(_summary_line(load_state()))


def cmd_config():
    state = load_state()
    print("token-saver config / state:")
    for key in ("enabled", "footer", "verbosity_rate", "directive_strength"):
        print(f"  {key}: {state.get(key)}")
    print()
    print(_statusline_snippet())


def cmd_report():
    state = load_state()
    report = build_report(PLUGIN_ROOT, state)
    if not report.get("available"):
        print("token-saver: usage unavailable "
              "(no transcript found for this session yet).")
        return
    totals = report["totals"]
    savings = report["savings"]
    print("token-saver report")
    print("- Measured (authoritative) -")
    print(f"  input:  {totals['input']:,} tok")
    print(f"  output: {totals['output']:,} tok")
    print(f"  cache:  read {totals['cache_read']:,} / "
          f"create {totals['cache_creation']:,} tok")
    print(f"  turns:  {totals['turns']}")
    print(f"  cost:   ${report['cost_usd']:.4f}  (model: {totals['model']})")
    print("- Estimated savings (MODELED, not a measurement) -")
    print(f"  ~ {savings['saved_output_tokens']:,} output tok saved "
          f"(~${report['saved_usd']:.4f})")
    print(f"  assumes {int(savings['rate'] * 100)}% terser output; "
          f"minus {savings['directive_overhead_tokens']:,} tok directive overhead")
    print("  Note: modeled estimate, not a billing measurement.")


def main():
    parser = argparse.ArgumentParser(prog="save-tokens")
    parser.add_argument(
        "action",
        choices=["on", "off", "report", "summary", "config"])
    args = parser.parse_args()
    {
        "on": cmd_on,
        "off": cmd_off,
        "report": cmd_report,
        "summary": cmd_summary,
        "config": cmd_config,
    }[args.action]()


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m unittest discover -s token-saver -t token-saver -p "test_cli.py" -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add token-saver/scripts/token_saver.py token-saver/tests/test_cli.py
git commit -m "feat(token-saver): add on/off/report/summary/config CLI"
```

---

## Task 9: UserPromptSubmit hook (`hooks/inject.py`)

**Files:**
- Create: `token-saver/hooks/inject.py`
- Test: `token-saver/tests/test_inject.py`

- [ ] **Step 1: Write the failing test**

`token-saver/tests/test_inject.py`:
```python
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
        # default state is disabled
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
        # enable first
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


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m unittest discover -s token-saver -t token-saver -p "test_inject.py" -v`
Expected: FAIL — hook file does not exist

- [ ] **Step 3: Write minimal implementation**

`token-saver/hooks/inject.py`:
```python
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
        changed = True
    if changed:
        try:
            save_state(state)
        except OSError:
            pass  # never break the user's prompt over a state write

    if state.get("enabled"):
        print(DIRECTIVE_TEMPLATE)
    sys.exit(0)


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m unittest discover -s token-saver -t token-saver -p "test_inject.py" -v`
Expected: PASS (4 tests)

- [ ] **Step 5: Commit**

```bash
git add token-saver/hooks/inject.py token-saver/tests/test_inject.py
git commit -m "feat(token-saver): add UserPromptSubmit hook (persist + inject)"
```

---

## Task 10: Register the hook (`hooks/hooks.json`)

**Files:**
- Create: `token-saver/hooks/hooks.json`

- [ ] **Step 1: Create hooks.json**

`token-saver/hooks/hooks.json`:
```json
{
  "description": "token-saver: inject economy directive while enabled",
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"${CLAUDE_PLUGIN_ROOT}/hooks/inject.py\"",
            "timeout": 10
          }
        ]
      }
    ]
  }
}
```

- [ ] **Step 2: Verify JSON validity**

Run: `python3 -c "import json; json.load(open('token-saver/hooks/hooks.json')); print('hooks OK')"`
Expected: `hooks OK`

- [ ] **Step 3: Commit**

```bash
git add token-saver/hooks/hooks.json
git commit -m "feat(token-saver): register UserPromptSubmit hook"
```

---

## Task 11: Statusline renderer (`scripts/statusline.py`)

**Files:**
- Create: `token-saver/scripts/statusline.py`
- Test: `token-saver/tests/test_statusline.py`

- [ ] **Step 1: Write the failing test**

`token-saver/tests/test_statusline.py`:
```python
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
        self.assertIn("OFF", out.stdout)  # default disabled

    def test_no_transcript_is_safe(self):
        out = run_sl({}, self.home)
        self.assertEqual(out.returncode, 0)
        # must not raise; prints a placeholder or empty line
        self.assertNotIn("Traceback", out.stderr)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m unittest discover -s token-saver -t token-saver -p "test_statusline.py" -v`
Expected: FAIL — statusline file does not exist

- [ ] **Step 3: Write minimal implementation**

`token-saver/scripts/statusline.py`:
```python
#!/usr/bin/env python3
"""Status-line renderer. Reads the status-line payload (JSON) from stdin,
which includes transcript_path and session_id. Prints one short line. Fails
silently (empty line) on any error so it never breaks the status bar.

Caches by (transcript path, file size, mode) so it does not re-parse the whole
transcript on every render (spec section 13.4)."""

import json
import os
import sys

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
        os.makedirs(home_dir(), exist_ok=True)
        with open(_cache_path(), "w") as f:
            json.dump(obj, f)
    except OSError:
        pass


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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m unittest discover -s token-saver -t token-saver -p "test_statusline.py" -v`
Expected: PASS (2 tests)

- [ ] **Step 5: Commit**

```bash
git add token-saver/scripts/statusline.py token-saver/tests/test_statusline.py
git commit -m "feat(token-saver): add cached statusline renderer"
```

---

## Task 12: Slash command (`commands/save-tokens.md`)

**Files:**
- Create: `token-saver/commands/save-tokens.md`

- [ ] **Step 1: Create the command (thin wrapper)**

`token-saver/commands/save-tokens.md`:
```markdown
---
description: Toggle token-saver economy mode and view token usage / savings (on|off|report|summary|config)
argument-hint: "[on|off|report|summary|config]"
allowed-tools: Bash(python3:*)
---

Run the token-saver CLI with the user's argument and show its output verbatim. Do not add commentary.

!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/token_saver.py" ${ARGUMENTS:-report}`
```

- [ ] **Step 2: Verify the CLI path resolves locally (sanity, not via Claude)**

Run: `python3 "$(pwd)/token-saver/scripts/token_saver.py" report`
Expected: prints either a report or `token-saver: usage unavailable ...` and exits 0.

- [ ] **Step 3: Commit**

```bash
git add token-saver/commands/save-tokens.md
git commit -m "feat(token-saver): add /save-tokens slash command"
```

---

## Task 13: compress-prompt skill (`skills/compress-prompt/SKILL.md`)

**Files:**
- Create: `token-saver/skills/compress-prompt/SKILL.md`

- [ ] **Step 1: Create the skill**

`token-saver/skills/compress-prompt/SKILL.md`:
```markdown
---
name: compress-prompt
description: Use when the user explicitly asks to shrink/compress a verbose prompt or spec to save tokens. Produces a meaning-preserving compressed version, shows before/after token estimate and a diff, and requires explicit confirmation before it is used. Never automatic; never changes meaning.
---

# Compressing a Prompt (opt-in, confirm-first)

This skill shrinks a verbose prompt the user provides. It NEVER runs automatically
and NEVER changes meaning. It does not classify or "detect" meaning change (that
would require an extra model call — out of scope).

## Steps

1. Take the user's draft prompt (the text they want compressed).
2. Produce a compressed version that preserves EVERY requirement, constraint, and
   piece of intent. Only remove: filler, politeness padding, redundancy, repeated
   context. Do not drop any instruction, file name, number, or acceptance criterion.
3. Estimate tokens before and after using ~4 characters per token (rough estimate).
4. Show the user:
   - the compressed version in a code block,
   - a short bullet list of what was cut (categories, not a full word-diff),
   - `Before: ~N tok -> After: ~M tok (~X% smaller, rough estimate)`.
5. Ask the user to confirm: "Use the compressed version, or keep the original?"
6. Do nothing further until the user responds. The compressed text is only used if
   the user re-submits / approves it. If they decline, keep the original unchanged.

## Hard rules
- Never auto-apply the compressed prompt.
- Never alter meaning to make it shorter. If a section cannot be shortened without
  risking meaning, leave it as-is and say so.
```

- [ ] **Step 2: Verify frontmatter parses**

Run:
```
python3 -c "import re,sys; t=open('token-saver/skills/compress-prompt/SKILL.md').read(); assert t.startswith('---') and t.count('---')>=2 and 'name: compress-prompt' in t; print('SKILL frontmatter OK')"
```
Expected: `SKILL frontmatter OK`

- [ ] **Step 3: Commit**

```bash
git add token-saver/skills/compress-prompt/SKILL.md
git commit -m "feat(token-saver): add opt-in compress-prompt skill"
```

---

## Task 14: README + full test suite + manual integration check

**Files:**
- Create: `token-saver/README.md`

- [ ] **Step 1: Run the entire test suite**

Run: `python3 -m unittest discover -s token-saver -t token-saver -p "test_*.py" -v`
Expected: all tests PASS (tokens, directive, state, transcript_parser, estimator, meter, cli, inject, statusline).

- [ ] **Step 2: Write the README**

`token-saver/README.md`:
```markdown
# token-saver

A user-toggleable Claude Code plugin that reduces token cost while enabled — by
injecting a short "economy mode" directive (terser output + tool-output discipline)
via a `UserPromptSubmit` hook — and reports measured session usage plus a clearly
labeled, modeled savings estimate. It never rewrites your prompts and never changes
the substance of an answer.

## Commands
- `/save-tokens on` — enable economy mode (prints a statusline snippet to paste).
- `/save-tokens off` — disable; prints a measured session summary.
- `/save-tokens report` — measured usage + modeled savings estimate.
- `/save-tokens summary` — one-line tally.
- `/save-tokens config` — show state/config + statusline snippet.

## What it does NOT do
- It does not rewrite your prompts (a `UserPromptSubmit` hook cannot replace prompt
  text; the original always reaches the model).
- "Tokens saved" is a modeled estimate, not a billing measurement.

## Optional: live statusline
Run `/save-tokens config` and paste the printed `statusLine` block into your
`settings.json`.

## Prompt compression (opt-in)
Ask to "compress this prompt" to invoke the `compress-prompt` skill: it shows a
meaning-preserving compressed version + token delta and asks you to confirm. Nothing
is applied automatically.

## Configuration
Edit `~/.claude/token-saver/config.json` (created from the bundled `config.json`) to
adjust the assumed `verbosity_rate` and the pricing table. Verify pricing against
current Anthropic rates.
```

- [ ] **Step 3: Manual integration check (document results)**

Install/enable the plugin in Claude Code, then verify:
1. `/save-tokens on` → prints "economy mode ON" and a statusline snippet; `~/.claude/token-saver/state.json` shows `"enabled": true`.
2. Send a normal message → responses are observably terser; no loss of substance.
3. `/save-tokens report` → shows measured tokens for the session and a labeled estimate.
4. `/save-tokens off` → prints a session summary; `state.json` shows `"enabled": false`; subsequent turns inject nothing.

If `${CLAUDE_PLUGIN_ROOT}` does not expand inside the command body in your Claude Code version, fall back to the absolute script path printed by `/save-tokens config`, or invoke the script directly. (This is the one runtime-dependent item; see spec section 19.)

- [ ] **Step 4: Commit**

```bash
git add token-saver/README.md
git commit -m "docs(token-saver): add README; full suite green"
```

---

## Self-Review (completed during planning)

**Spec coverage:**
- §2 guarantees → directive priority (Task 3), no prompt rewriting (Task 9 only persists/injects), honest labeling (Task 8 report wording), zero-overhead OFF (Task 9 prints nothing when disabled).
- §3–4 hook reality / payload → Task 9 reads stdin defensively, tolerates empty/missing fields.
- §5 architecture → Tasks 9–11.
- §6 components → Tasks 1–13 (note: added `core/tokens.py` and `core/directive.py` beyond the spec's four core modules, to keep the directive single-sourced and token-counting DRY).
- §7 state → Task 4 (atomic, fault-tolerant, env override for tests).
- §8 directive → Task 3.
- §9 tool-output control + carve-out → encoded in directive (Task 3); behavioral.
- §10 measurement + discovery → Task 5 (persisted hint + session-id glob fallback + unavailable).
- §11 savings/cost (clamped rate, computed overhead, pricing) → Task 6.
- §12 commands → Tasks 8 & 12.
- §13 statusline (failure-safe + cache) → Task 11.
- §14 compress-prompt → Task 13.
- §15 failure modes → graceful degradation across Tasks 4, 5, 9, 11.
- §16 success criteria → Task 14 manual integration check.
- §17 out-of-scope → nothing implements rewriting/classification/settings-editing.

**Placeholder scan:** none — every code/step is concrete.

**Type/name consistency:** `estimate_tokens`, `load_state`/`save_state`/`load_config`/`home_dir`/`state_path`, `find_transcript`/`parse_usage` (keys: available/input/output/cache_read/cache_creation/model/turns), `effective_rate`/`cost`/`estimate_savings` (keys: saved_output_tokens/rate/directive_overhead_tokens/gross_estimate), `build_report` (keys: available/transcript/totals/cost_usd/savings/saved_usd) — used consistently across Tasks 2–13.
