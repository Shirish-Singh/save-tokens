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
