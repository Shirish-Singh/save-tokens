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
    savings = estimate_savings(totals, state.get("turns_active", 0),
                               state.get("verbosity_rate", 0.2),
                               directive_tokens, cap,
                               total_turns=totals["turns"])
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
