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
                     cap=0.35, total_turns=None):
    rate = effective_rate(verbosity_rate, cap)
    output = totals.get("output", 0) or 0
    turns_active = turns_active or 0
    # Only attribute savings to the portion of the session the directive was
    # actually injected. If total_turns is unknown, assume all were active.
    if total_turns is None:
        active_fraction = 1.0
    elif total_turns > 0:
        active_fraction = max(0.0, min(1.0, turns_active / total_turns))
    else:
        active_fraction = 0.0
    active_output = output * active_fraction
    raw = active_output * (rate / (1 - rate)) if rate < 1 else 0
    overhead = turns_active * (directive_tokens or 0)
    saved = max(0, round(raw - overhead))
    return {
        "saved_output_tokens": saved,
        "rate": rate,
        "directive_overhead_tokens": overhead,
        "gross_estimate": round(raw),
        "turns_active": turns_active,
        "active_fraction": round(active_fraction, 3),
    }
