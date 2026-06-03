# token-saver — Design Spec v2.1 (Implementation Ready)

**Date:** 2026-06-03
**Status:** Implementation-ready
**Scope:** Claude Code plugin using a `UserPromptSubmit` hook + transcript-based accounting
**Author:** Shirish (with Claude)

---

## 1. Purpose

`token-saver` is a user-toggleable Claude Code plugin that:

1. Reduces observed token-usage drivers (mainly **output verbosity** and **tool-output amplification**).
2. Does **not** alter the meaning, correctness, or completeness of outputs.
3. Provides:
   - **measured** session usage (authoritative), and
   - a **modeled** savings estimate (heuristic, clearly labeled).

It does **not**: rewrite user prompts automatically, guarantee token savings, or modify billing.

---

## 2. Core guarantees (hard constraints)

1. **Semantic preservation** — never omit user-requested requirements; never remove
   correctness-critical steps.
2. **No silent rewriting** — the user prompt is never modified by hooks.
3. **Measurement honesty** — only billed tokens are "measured"; savings are always
   explicitly labeled as modeled.
4. **Zero-overhead OFF mode** — when disabled, the hook exits immediately with no output.

---

## 3. Claude Code hook reality model (critical)

### 3.1 Hook type used
- `UserPromptSubmit` only.

### 3.2 Guaranteed behavior (assumption-safe)
- Input is JSON via stdin.
- The hook may: exit `0` → allow prompt; exit non-zero → block prompt; optionally print
  additional context that is added to the model's context for that turn.

### 3.3 NOT guaranteed (must degrade gracefully)
- Exact payload schema fields may vary by Claude Code version.
- `transcript_path` may or may not be present in the hook payload.
- Tool outputs are **not** directly interceptable by this hook.
- Token `usage` is only available in the transcript **after** a turn completes.

### 3.4 Safe design principle
Everything must degrade gracefully if a field is missing. No crash, no silent guessing.

---

## 4. Hook payload contract (robust assumption layer)

### 4.1 Expected (best case)
```json
{
  "session_id": "string",
  "transcript_path": "/path/to/session.jsonl",
  "cwd": "/workspace/path",
  "prompt": "user text",
  "model": "claude-xxx"
}
```

### 4.2 Minimal guaranteed (fallback-safe)
We assume **only**:
```json
{ "prompt": "string" }
```
Everything else is optional and handled defensively.

---

## 5. Architecture overview

```
UserPromptSubmit hook (inject.py)
        │
        ├── load state (~/.claude/token-saver/state.json)
        │
        ├── if transcript_path present → persist it into state.json   (see §6.1)
        │
        ├── if disabled → exit 0 (no output)
        │
        ├── if enabled → print economy directive (§8)
        │
        └── exit 0 (never blocks, unless explicitly configured)
```

The slash command and statusline run via **Bash, not via the hook**, so they do not
receive the hook payload. They rely on the **persisted `transcript_path`** in state
(written by the hook) to locate the session transcript. See §6.1 and §10.1.

---

## 6. Components

```
token-saver/
├── .claude-plugin/
│   └── plugin.json            # MANDATORY location for the manifest
├── hooks/
│   ├── hooks.json             # registers UserPromptSubmit -> inject.py
│   └── inject.py              # hook body: persist transcript path; if ON, emit directive
├── commands/
│   └── save-tokens.md         # /save-tokens on|off|report|summary|config (thin wrapper)
├── core/
│   ├── state.py               # load/save state.json (atomic, fault-tolerant)
│   ├── meter.py               # orchestrates measured usage + estimate for reports
│   ├── estimator.py           # modeled savings math (§11)
│   └── transcript_parser.py   # defensive JSONL parsing (§10)
├── scripts/
│   ├── token_saver.py         # deterministic CLI: toggle/report/summary/config
│   └── statusline.py          # optional live status-line counter
├── config.json                # pricing table + assumptions (editable)
└── README.md
```

> **Note (fix from v2):** the manifest lives at `.claude-plugin/plugin.json`. A
> root-level `plugin.json` will not be loaded by the current Claude Code plugin loader.
> Verify against the loader during the build (§19).

---

## 7. State model (edge-safe)

### 7.1 Location
`~/.claude/token-saver/state.json`

### 7.2 Schema
```json
{
  "enabled": false,
  "footer": false,
  "verbosity_rate": 0.2,
  "directive_strength": "medium",
  "last_transcript_path": null,
  "last_session_id": null
}
```

### 7.3 Defaults & rationale
| Field | Default | Rationale |
|-------|---------|-----------|
| `enabled` | `false` | safety-first |
| `footer` | `false` | per-turn footer costs tokens; statusline preferred |
| `verbosity_rate` | `0.2` | conservative estimate |
| `directive_strength` | `medium` | avoids over-compression |
| `last_transcript_path` | `null` | written by hook so the CLI can find the transcript (§6.1, §10.1) |

State writes are **atomic** (write-temp-then-rename) and tolerate a missing/corrupt file
by falling back to defaults.

---

## 8. Economy directive (injected only when enabled)

### 8.1 Injected text (hard-coded template)
```
[token-saver: economy mode]
Constraints:
- Be concise but complete.
- Do not omit required steps or correctness-critical details.
- Avoid repetition and unnecessary explanation.
- Prefer structured formatting when it aids clarity.
- Do not echo tool outputs unless explicitly requested; summarize large outputs to
  their key sections — EXCEPT when investigating an error/failure, where full output
  (stack traces, error text) must be preserved.
Priority: Correctness > Completeness > Conciseness
```

### 8.2 Design notes
- Priority ordering prevents the "verbosity increase paradox" (§15.1): conciseness is
  explicitly the **lowest** priority, so the model never sacrifices correctness for it.
- The template is **short and fixed**, so its token cost is **computable** (§11.4).
- If OFF, `inject.py` prints nothing and exits `0` (zero overhead).

---

## 9. Tool-output control (high impact)

Tool/file output dominates token cost in Claude Code, so this is the primary real-world
lever.

### 9.1 Behavior (via the directive)
While enabled, the model should:
- summarize large tool outputs by default,
- avoid full JSON / whole-file echoes,
- truncate repetitive dumps and extract key sections only.

### 9.2 Carve-out (correctness safety)
**Do not summarize** tool output when investigating errors or failures — full stack
traces and error text are exactly what's needed there. (Encoded in the directive, §8.1.)

### 9.3 Explicit override
User can request full output any time: "show raw tool output" / "no summarization".

---

## 10. Measurement system (robust + defensive)

### 10.1 Source of truth & transcript discovery
- Source of truth: the session `transcript.jsonl` `usage` fields.
- **Discovery:** the CLI/statusline read `last_transcript_path` from `state.json`
  (persisted by the hook, §6.1). If absent, fall back to the known Claude Code
  convention (`~/.claude/projects/<cwd-hash>/<session>.jsonl`) discovered during the
  build (§19); if still not found, report `usage: "unavailable"`.

### 10.2 Expected structure (best case)
```json
{ "role": "assistant",
  "usage": { "input_tokens": 1200, "output_tokens": 800, "cache_read": 0, "cache_write": 0 } }
```
(Lines are read individually from JSONL; field names verified against a real transcript
during the build.)

### 10.3 Fallback parsing rules
- If structured `usage` is missing: attempt per-message scanning for known field names.
- If still unavailable: emit `usage: "unavailable"`. **Never guess silently.**

---

## 11. Savings model (modeled, bounded)

### 11.1 Framing
Always presented as a **modeled equivalence, not a measurement.**

### 11.2 Effective rate (clamped)
```
effective_rate = min(verbosity_rate, 0.35)
```
- `verbosity_rate` is user-configurable (default `0.2`).
- Hard cap `0.35` prevents exaggerated claims. (The v2 "session_observed_variance_cap"
  term is dropped — there is no dynamic variance observation, so it was undefined.)

### 11.3 Estimate
```
estimated_saved_output_tokens =
    actual_output_tokens × (effective_rate / (1 − effective_rate))
    − directive_overhead
```

### 11.4 Directive overhead (computed, not measured)
The directive is a known fixed template, so its cost is **computed by tokenizing the
template**, not measured from the transcript:
```
directive_overhead = turns_active × tokens(directive_template)
```
Fallback default if tokenization is unavailable: `120 tokens/turn`.

### 11.5 Pricing table (editable; "verify current pricing")
| Model | input $/MTok | output $/MTok |
|-------|--------------|---------------|
| Opus  | 15 | 75 |
| Sonnet| 3  | 15 |
| Haiku | 1  | 5  |

Model auto-detected from the transcript when present; else from payload `model`; else
`config` default.

---

## 12. Command behavior

| Command | Behavior |
|---------|----------|
| `/save-tokens on` | `enabled=true`; prints "economy mode ON" + statusline snippet to paste. |
| `/save-tokens off` | `enabled=false`; prints **measured** session summary only (no estimate emphasis). |
| `/save-tokens report` | (1) measured usage [authoritative], (2) estimated savings [labeled], (3) assumptions, (4) directive overhead. |
| `/save-tokens summary` | One line, e.g. `Session: 12.4k tokens \| Mode: ON \| Est. saved: ~2.1k (model-based)`. |
| `/save-tokens config` | Show/edit `verbosity_rate`, `directive_strength`, pricing, `footer`; prints statusline snippet. |

All deterministic work runs in `scripts/token_saver.py` via Bash; `commands/save-tokens.md`
is a thin wrapper.

---

## 13. Statusline (first-class UX)

### 13.1 Principle
Zero prompt cost, continuous feedback, **preferred** surface over the per-turn footer.

### 13.2 Format
```
💰 TS: ~2.1k saved | $0.18 | ON
```

### 13.3 Failure-safe
- If statusline is unsupported/misconfigured, it disables **silently**; the plugin keeps working.
- The plugin does not edit user `settings.json`; the `config`/`on` commands print the exact
  snippet to paste.

### 13.4 Performance
The statusline must not re-parse the entire transcript on every render. Use an
incremental read (track file offset/size) or a short-lived cache so large sessions don't stutter.

---

## 14. `compress-prompt` skill (explicit, opt-in, never automatic)

### 14.1 Behavior
When explicitly invoked: produce a compressed version that preserves **every** requirement,
show a before→after token estimate and a diff of what was cut.

### 14.2 Hard rule
No `compress-prompt` output is ever treated as final or auto-applied. It is used only if
the **user re-submits** it.

---

## 15. Failure modes

### 15.1 Verbosity-increase paradox
A directive that says "be complete" can lengthen output. **Mitigation:** keep the
directive short; rank conciseness lowest (§8).

### 15.2 Tool-output explosion
Tools dominate token usage. **Mitigation:** summarization bias (§9), with the error/debug
carve-out (§9.2).

### 15.3 Missing usage data
Transcript incomplete/unavailable. **Mitigation:** degrade gracefully; report
`usage: "unavailable"` (§10.3).

### 15.4 Transcript not locatable by the CLI
The command runs outside the hook. **Mitigation:** hook persists `last_transcript_path`
(§6.1); convention fallback; else `unavailable`.

### 15.5 User misinterpretation
Users may read "saved" as a billing reduction. **Mitigation:** always label as
*modeled estimate, not a billing measurement.*

---

## 16. Success criteria

- `/save-tokens on|off` reliably flips state; `off` shows a measured summary.
- Works even with the minimal hook payload (§4.2); never blocks prompts unless explicitly configured.
- Produces stable **measured** usage reports; estimated savings never presented as billing fact.
- Statusline works independently of transcript availability and degrades silently.
- Tool-output reduction is observable in long sessions, with the error/debug carve-out respected.
- `compress-prompt` never alters meaning and is never auto-applied.
- When OFF, zero behavioral or token overhead from the hook.

---

## 17. Out of scope (YAGNI)

- Automatic/silent rewriting of user prompts.
- Persistent cross-session analytics / dashboards.
- Modifying Claude `settings.json` automatically.
- Any billing-manipulation claim or deterministic savings guarantee.
- **Meaning-change detection / prompt-rewrite classification.** Would require an extra
  LLM call per turn (added cost + latency) — violates the "nothing that increases token
  usage" rule. `compress-prompt` (§14) stays a plain, confirm-first rewrite with no classifier.

---

## 18. Key improvements vs v1

- Fallback-safe payload + transcript handling (no completeness assumptions).
- Savings reframed as a **bounded** modeled estimate (cap 0.35).
- **Tool-output control** added (major real-world lever).
- Directive ambiguity fixed (priority ordering; no "never omit" phrasing that backfires).
- Statusline promoted to first-class UX, with perf + failure-safe rules.
- Explicit failure-mode handling.
- **(v2.1)** Manifest restored to `.claude-plugin/plugin.json`; transcript-discovery gap
  closed via persisted `last_transcript_path`; directive overhead reframed as *computed*;
  undefined variance term removed; error/debug carve-out for tool-output summarization.

---

## 19. Open questions for implementation plan

- Exact transcript JSONL `usage` schema (verify against a real transcript).
- Claude Code transcript path convention for the discovery fallback (§10.1).
- `statusLine` settings snippet format for the installed plugin path.
- `plugin.json` / `hooks.json` fields required by the current plugin loader (§6).
