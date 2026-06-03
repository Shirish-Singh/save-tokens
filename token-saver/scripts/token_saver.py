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


def _measured_summary_line(state):
    report = build_report(PLUGIN_ROOT, state)
    mode = "ON" if state.get("enabled") else "OFF"
    if not report.get("available"):
        return f"Session: usage unavailable | Mode: {mode}"
    totals = report["totals"]
    total = totals["input"] + totals["output"]
    return (f"Session: {_fmt_k(total)} tokens "
            f"(in {_fmt_k(totals['input'])} / out {_fmt_k(totals['output'])}) | "
            f"${report['cost_usd']:.4f} | Mode: {mode}")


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
    print(_measured_summary_line(state))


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
