# token-saver — Design Spec

**Date:** 2026-06-03
**Status:** Approved (design), pending implementation plan
**Author:** Shirish (with Claude)

## 1. Purpose

A user-toggleable Claude Code **plugin** that reduces token cost during a session
**without compromising the substance of any output and without changing the meaning
of any prompt**, and that reports a **rough, honestly-labeled estimate** of tokens
(and dollars) saved.

The plugin is enabled/disabled by the user. While enabled it nudges behavior toward
token economy (terser output, disciplined context use) and measures usage. Actual
*prompt rewriting* is never automatic — it is a separate, explicit, confirm-first tool.

## 2. Core constraints (non-negotiable)

1. **Never change the meaning** of a user's prompt. No silent rewriting.
2. **Never compromise output substance** — no omitted info, no skipped steps, no
   shortened answers that drop content. Economy mode trims *padding*, not *content*.
3. **Honest numbers.** "Tokens saved" is a counterfactual estimate and is always
   labeled as a modeled estimate with its assumption shown. Measured usage/cost is
   shown separately as measured.
4. User can turn it **on/off** at any time.

## 3. Key technical reality (drives the architecture)

A Claude Code `UserPromptSubmit` hook can **add** context or **block** a prompt — it
**cannot rewrite the user's typed prompt in place**. The original prompt always reaches
the model. Therefore:

- Automatic "shrink the user's words" is **not possible** and is **out of scope**.
- The achievable, controllable savings levers are:
  - **Output verbosity** (output tokens cost ~5× input) — tunable via an injected directive.
  - **Context discipline** (avoid whole-file re-reads, large echoes) — tunable via directive.
- "Tokens saved" can never be a hard measurement (the un-generated response is unobservable),
  so it is always a transparent model.

This is the **Hybrid** activation model: hook handles always-on compact-output +
measurement; prompt rewriting is manual/opt-in only.

## 4. Components / file layout

```
token-saver/
├── .claude-plugin/plugin.json      # plugin manifest
├── commands/save-tokens.md         # /save-tokens on|off|report|summary|config
├── hooks/hooks.json                # registers UserPromptSubmit hook -> inject.py
├── skills/compress-prompt/SKILL.md # explicit, confirm-first prompt rewriter
├── scripts/
│   ├── token_saver.py              # deterministic: toggle state, build report/summary/config
│   ├── inject.py                   # UserPromptSubmit hook body: if ON, emit economy directive
│   └── statusline.py               # optional live status-line counter
├── config.json                     # pricing table + assumptions (editable)
└── README.md
```

### 4.1 State & data
- **Global state:** `~/.claude/token-saver/state.json`
  - `{ "enabled": bool, "footer": bool, "verbosity_rate": 0.25, "model": "auto" }`
- **Usage numbers:** recomputed on demand from the session transcript (JSONL). Hooks
  receive `transcript_path` and `session_id` on stdin. No persisted running tally
  (avoids corruption / drift).
- **Config:** `config.json` holds the pricing table and default assumptions; copied to
  `~/.claude/token-saver/config.json` on first run so the user can edit without touching
  the plugin install.

## 5. The economy-mode directive (injected by hook while ON)

`inject.py` reads stdin JSON, checks `state.enabled`. If ON, it prints (~100 tokens)
a directive added to context for that turn:

- **Output:** no preamble/postamble, no "here's what I did" recaps unless asked, no
  hedging/filler, tight formatting. Answer fully; stop padding.
- **Context discipline:** prefer targeted reads (`offset`/`limit`) over whole-file dumps;
  don't re-read unchanged files; don't echo large tool outputs back into chat.
- **Hard guardrail (verbatim intent):** "Never omit information the user actually needs,
  never skip steps, never change the substance of an answer to save tokens."

If OFF, `inject.py` prints nothing and exits 0 (zero overhead).

The directive's ~100-token/turn injection cost is subtracted in the savings report so the
reported number is not inflated.

## 6. Measurement & estimate methodology

`token_saver.py` parses the transcript JSONL and reads per-assistant-turn `usage`
fields.

**Measured (precise), shown as measured:**
- Input, output, cache-read, cache-write tokens summed for the session.
- Dollar cost via pricing table (per model).
- Number of turns economy mode was active.

**Estimated (modeled), shown as estimate with assumption inline:**
- `est_output_saved = actual_output × (rate / (1 − rate))` where `rate` is the
  configurable assumed verbosity reduction (default **0.25**).
- Minus directive injection overhead: `turns_active × ~100` input tokens.
- Rendered like: `≈ 3,100 output tok saved (assumes 25% terser; rough model, not a
  measurement)`.

Pricing defaults (editable, flagged "verify current pricing"):
| Model | input $/MTok | output $/MTok |
|-------|--------------|---------------|
| Opus  | 15 | 75 |
| Sonnet| 3  | 15 |
| Haiku | 1  | 5  |

Model is auto-detected from the transcript when possible; falls back to `config.model`.

## 7. Display surfaces

All read from the same meter in `token_saver.py`.

- **`/save-tokens report`** — full breakdown (measured tokens by type, est. saved by
  category, $ equivalent, turns active). Primary view.
- **`/save-tokens summary`** — cumulative one-liner; also auto-printed on `/save-tokens off`.
- **Statusline** (`statusline.py`) — live, zero chat-noise counter, e.g.
  `💰 ~3.1k tok saved (~$0.23)`. **Recommended live view.** Requires the user to add one
  `statusLine` entry to settings; the command prints the exact snippet to paste. The
  plugin does **not** edit user settings automatically.
- **Per-turn footer** — **OFF by default.** Honest tradeoff: a per-turn footer can only
  be produced by instructing Claude to append it, which costs tokens every turn and is
  unreliable — self-defeating. Opt-in via `config.footer = true`. Statusline is preferred.

## 8. The `compress-prompt` skill (explicit, opt-in, never automatic)

The "don't change meaning" firewall. Invoked by the user when they have a verbose
prompt/spec to shrink. Behavior:
1. Take the user's draft; produce a compressed version that preserves **every**
   requirement (strips filler, redundancy, politeness padding only).
2. Show **before → after** token estimate and a diff of what was cut.
3. **Require explicit confirmation** before the compressed version is used. No silent
   rewriting under any circumstance.

## 9. Commands

| Command | Action |
|---------|--------|
| `/save-tokens on` | Set `enabled=true`. Confirms economy mode active. |
| `/save-tokens off` | Set `enabled=false`. Prints session summary. |
| `/save-tokens report` | Full measured + estimated breakdown for this session. |
| `/save-tokens summary` | One-line cumulative tally. |
| `/save-tokens config` | Show/edit verbosity rate, pricing, footer toggle; prints statusline snippet. |

All deterministic work runs in `token_saver.py` via Bash; the command markdown is a thin wrapper.

## 10. Out of scope (YAGNI)

- Automatic/silent rewriting of user prompts (mechanically impossible + violates constraint 1).
- Aggressive per-turn confirmation round-trips (Approach C) — safeguards would cost more than saved.
- Cross-session persistent analytics / dashboards. Per-session report only.
- Editing the user's `settings.json` automatically.

## 11. Success criteria

- `/save-tokens on|off` reliably flips state; `off` shows a summary.
- While ON, responses are observably terser with no loss of substance, and context
  reads are more targeted.
- `/save-tokens report` prints measured usage + a clearly-labeled savings estimate
  with its assumption visible.
- Statusline snippet works when pasted into settings.
- `compress-prompt` never alters meaning and always confirms before use.
- When OFF, zero behavioral or token overhead from the hook.

## 12. Open questions for implementation plan

- Exact transcript JSONL schema for `usage` (verify against a real transcript during build).
- `statusLine` settings snippet format for the installed plugin path.
- Plugin manifest fields required by the current Claude Code plugin loader.
