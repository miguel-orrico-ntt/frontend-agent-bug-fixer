---
name: session-analyzer
description: "Analyze GitHub Copilot VS Code session debug logs and generate a structured report covering duration, token usage, model usage, agent/subagent breakdown, skill loading, hook execution, tool calls, errors, and efficiency metrics. Use this skill whenever the user asks to analyze a session, review session performance, generate a session report, understand what happened in a Copilot session, check token consumption, compare sessions, audit agent pipelines, or asks questions like \"what did the agents do?\", \"how many tokens were used?\", \"which skills were loaded?\", \"how long did the session take?\", or \"show me the session breakdown\". Also use when the user says \"session analysis\", \"session report\", \"session log\", \"session stats\", \"session metrics\", or wants to understand the cost, efficiency, or behaviour of a past Copilot agentic session — even if they don't use the word \"session\" explicitly (e.g. \"what just happened?\", \"analyze the last run\")."
---

# Session Analyzer

Generate a structured analysis report from GitHub Copilot VS Code session debug logs. The report covers: timing, token usage, model distribution, agent/subagent pipelines, skill loading (with per-file breakdown), hook execution, tool usage, installed tooling ecosystem, errors, and cross-session comparison.

## Reference files

Read these as needed during analysis — they contain schemas, scripts, and report templates:

| File | Read when | Content |
|------|-----------|---------|
| `references/log-schema.md` | Understanding log structure or event types | Log location, directory contents, JSONL event schema with all fields and types |
| `references/extraction-script.md` | Running Step 3 | Per-file Python extraction script and output field reference |
| `references/skill-file-analysis.md` | Running Step 5 | Skill file attribution logic, extraction script, metrics, narration guidelines |
| `references/tooling-ecosystem.md` | Running Step 6 | Tool taxonomy (15 categories), detection patterns, classification algorithm, extraction script, influence assessment |
| `references/report-template.md` | Assembling the report (Step 7) | Full report template with all sections and comparison template |

## Analysis procedure

Parse JSONL files via terminal commands — never read raw logs into chat context.

### Step 1: Identify the session

Check `VSCODE_TARGET_SESSION_LOG` first. To list available sessions: `ls -lt <debug-logs-dir>/ | head -20`

### Step 2: Inventory log files

`ls <session-dir>/` — note `main.jsonl` and every `runSubagent-*.jsonl`. Skip `title-*` files.

### Step 3: Extract metrics per log file

Run the extraction script from `references/extraction-script.md` against each JSONL file (main + all subagent files). It extracts LLM calls, tokens, models, tool calls, hooks, skills, errors, and timing in one pass.

### Step 4: Build the child session map

From `child_session_ref` events in `main.jsonl`, map each subagent invocation to its log file. Extract `session_start` for versions and `user_message` for the user's prompt.

### Step 5: Extract skill file loading data ⚠️ MANDATORY — do not summarise, do not skip

Read `references/skill-file-analysis.md` in full, then run its extraction script against the session directory. The script produces a JSON object with a `skills` map — **every key in that map must be rendered as its own `####` subsection** in the report, with a per-file table listing each file read, its read count, byte size, which agents read it, and its purpose. A single summary table of skill counts is **not sufficient** and must not replace the per-skill file tables.

Minimum output per skill:
- `####` heading with skill name, load count, and agent names
- File table: `| File | Reads | Size | Read By | Purpose |` — one row per unique file
- Scripts row in the table (if any `run_in_terminal` hit the skill directory)
- **Load cost** line (total bytes + estimated tokens)
- **Influence** line (one sentence on what the skill shaped)

If a skill loaded only `SKILL.md` and no reference files, still render the `####` subsection with the single-row table — do not collapse it into the summary overview table.

### Step 6: Extract installed tooling ecosystem

Run the tooling ecosystem script from `references/tooling-ecosystem.md`. It discovers all installed tools from `tools_*.json`, classifies them into categories, cross-references with actual `tool_call` events, and assesses influence.

### Step 7: Assemble the report

Read `references/report-template.md` and fill in all sections with extracted data. If a section has no data, write "None".

## Important guidelines

- **Parse in terminal, not in context.** Session logs can be tens of megabytes. Use `python3 -c` scripts. Never read raw JSONL into chat context.
- **Process all files.** `main.jsonl` only covers the main thread. Subagent data lives in separate `runSubagent-*.jsonl` files.
- **Token counts are authoritative.** Use `attrs.inputTokens` / `attrs.outputTokens` from `llm_request` events — these are actual API-reported counts.
- **Duration from subagent events.** The `subagent` event's `dur` field has total runtime in ms. Prefer over timestamp arithmetic.
- **Skill file attribution is non-negotiable.** Every skill must have its own `####` subsection with a per-file table — never collapse multiple skills into a single row in a summary-only table. A summary table (`### Skill File Heatmap`) is allowed *in addition to* the per-skill subsections, never *instead of* them. See `references/skill-file-analysis.md` for the extraction script and exact table format.
- **Tooling ecosystem is mandatory.** Always produce the "Installed Tooling Ecosystem" section. Read `references/tooling-ecosystem.md` for taxonomy, scripts, classification, and narration guidelines.
- **Narrate tools specifically.** Don't just say "called 4 times" — describe what the tool *did* using evidence from `tool_call` results.
- **Report dormant tool cost.** Tools in `tools_*.json` but never called still consume prompt tokens. Estimate and report overhead.
- **Agent names from filenames.** Pattern: `runSubagent-<AgentName>-<toolCallId>.jsonl`. Also in `subagent` event's `attrs.agentName`.
- **Hook names from commands.** Extract from `attrs.command` by taking the script filename (e.g. `agora_duplicate_check.py` → `agora_duplicate_check`).
- **Identify pipeline patterns.** Use `child_session_ref` event order to reconstruct agent invocation sequence.
- **Round large numbers.** Use `2.4M` not `2400000`, `35K` not `35000`.
- **Be specific about models.** Report exact model ID string (e.g. `claude-sonnet-4.6`, not "Sonnet").
