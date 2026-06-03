# token-saver - in Beta

A user-toggleable Claude Code **plugin** that reduces token cost during a session
**without compromising the substance of any output and without changing the meaning
of any prompt** — and reports a rough, honestly-labeled estimate of tokens (and dollars)
saved.

The plugin itself lives in [`token-saver/`](token-saver/); this repo doubles as its
Claude Code marketplace.

## Install

```
/plugin marketplace add Shirish-Singh/token-saver
/plugin install token-saver@token-saver
```

Requires `python3` on the machine. No other dependencies.

## Use

- **Enable/disable** at any time: `/token-saver on | off`.
- While ON, a `UserPromptSubmit` hook injects a small **economy directive** — terser
  output, disciplined context use — that trims *padding*, never *content*.
- **Reports** usage and a clearly-labeled savings estimate:
  `/token-saver report`, `/token-saver summary`, optional live **statusline** counter
  (`/token-saver config` prints the snippet to paste).
- Separate, **confirm-first** `compress-prompt` skill to shrink verbose prompts on demand —
  never automatic, never changes meaning.

## Design principles

1. Never change the meaning of a prompt. No silent rewriting.
2. Never compromise output substance — trim padding, not content.
3. Honest numbers — "tokens saved" is shown as a modeled estimate with its assumption
   visible; measured usage/cost is shown separately.
4. Zero overhead when OFF.

## Docs

- Design spec: [`docs/superpowers/specs/2026-06-03-token-saver-design.md`](docs/superpowers/specs/2026-06-03-token-saver-design.md)
- Implementation plan: [`docs/superpowers/plans/2026-06-03-token-saver.md`](docs/superpowers/plans/2026-06-03-token-saver.md)

> Note: the dated spec/plan are historical design records and refer to the command by its
> earlier name `/save-tokens`; the shipped command is `/token-saver`.
