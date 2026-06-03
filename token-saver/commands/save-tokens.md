---
description: Toggle token-saver economy mode and view token usage / savings (on|off|report|summary|config)
argument-hint: "[on|off|report|summary|config]"
allowed-tools: Bash(python3:*)
---

Run the token-saver CLI with the user's argument and show its output verbatim. Do not add commentary.

!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/token_saver.py" ${ARGUMENTS:-report}`
