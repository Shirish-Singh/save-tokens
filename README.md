# save-tokens

A user-toggleable Claude Code **plugin** that reduces token cost during a session
**without compromising the substance of any output and without changing the meaning
of any prompt** — and reports a rough, honestly-labeled estimate of tokens (and dollars)
saved.

## Status

🚧 In design. The approved design spec lives at
[`docs/superpowers/specs/2026-06-03-token-saver-design.md`](docs/superpowers/specs/2026-06-03-token-saver-design.md).
Implementation plan is next.

## What it does

- **Enable/disable** at any time: `/save-tokens on | off`.
- While ON, a `UserPromptSubmit` hook injects a small **economy directive** — terser
  output, disciplined context use — that trims *padding*, never *content*.
- **Reports** usage and a clearly-labeled savings estimate:
  `/save-tokens report`, `/save-tokens summary`, optional live **statusline** counter.
- Separate, **confirm-first** `compress-prompt` skill to shrink verbose prompts on demand —
  never automatic, never changes meaning.

## Design principles

1. Never change the meaning of a prompt. No silent rewriting.
2. Never compromise output substance — trim padding, not content.
3. Honest numbers — "tokens saved" is shown as a modeled estimate with its assumption
   visible; measured usage/cost is shown separately.
4. Zero overhead when OFF.

See the [design spec](docs/superpowers/specs/2026-06-03-token-saver-design.md) for full detail.
