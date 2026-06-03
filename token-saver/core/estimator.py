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
