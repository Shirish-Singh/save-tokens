# token-saver

A user-toggleable Claude Code plugin that reduces token cost while enabled — by
injecting a short "economy mode" directive (terser output + tool-output discipline)
via a `UserPromptSubmit` hook — and reports measured session usage plus a clearly
labeled, modeled savings estimate. It never rewrites your prompts and never changes
the substance of an answer.

## Commands
- `/token-saver on` — enable economy mode (prints a statusline snippet to paste).
- `/token-saver off` — disable; prints a measured session summary.
- `/token-saver report` — measured usage + modeled savings estimate.
- `/token-saver summary` — one-line tally.
- `/token-saver config` — show state/config + statusline snippet.

## What it does NOT do
- It does not rewrite your prompts (a `UserPromptSubmit` hook cannot replace prompt
  text; the original always reaches the model).
- "Tokens saved" is a modeled estimate, not a billing measurement.

## Optional: live statusline
Run `/token-saver config` and paste the printed `statusLine` block into your
`settings.json`.

## Prompt compression (opt-in)
Ask to "compress this prompt" to invoke the `compress-prompt` skill: it shows a
meaning-preserving compressed version + token delta and asks you to confirm. Nothing
is applied automatically.

## Configuration
Edit `~/.claude/token-saver/config.json` (created from the bundled `config.json`) to
adjust the pricing table and `rate_cap`. The assumed `verbosity_rate` lives in
`~/.claude/token-saver/state.json`. Verify pricing against current Anthropic rates.

## Development
Tests are stdlib `unittest`, no third-party dependencies. From the repo root:

```
python3 -m unittest discover -s token-saver -t token-saver -p "test_*.py" -v
```
