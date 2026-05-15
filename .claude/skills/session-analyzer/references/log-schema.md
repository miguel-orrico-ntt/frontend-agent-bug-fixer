# Log Schema — Reference

Session debug log structure and JSONL event schema for GitHub Copilot VS Code sessions.

## Log location

Session debug logs live at the path provided by the `VSCODE_TARGET_SESSION_LOG` template variable. If that variable is not set, logs are at:

```
~/.vscode-server/data/User/workspaceStorage/<workspace-id>/GitHub.copilot-chat/debug-logs/<session-id>/
```

## Session directory contents

| File | Content |
|------|---------|
| `main.jsonl` | All events for the main thread (one JSON object per line) |
| `runSubagent-<AgentName>-<toolCallId>.jsonl` | Events for each subagent invocation |
| `title-<id>.jsonl` | Title generation child session (ignore) |
| `models.json` | Model configuration snapshot |
| `system_prompt_*.json` | System prompts per turn |
| `tools_*.json` | Tool definitions per turn |

To analyze the full session, read `main.jsonl` **and** every `runSubagent-*.jsonl` file.

## JSONL event schema

Every line is a JSON object with these common fields:

| Field | Type | Description |
|-------|------|-------------|
| `ts` | number | Unix timestamp in milliseconds |
| `dur` | number | Duration in milliseconds |
| `sid` | string | Session ID |
| `type` | string | Event type (see below) |
| `name` | string | Event name / label |
| `spanId` | string | Unique span identifier |
| `parentSpanId` | string | Parent span (for nesting) |
| `status` | string | `"ok"` or `"error"` |
| `attrs` | object | Type-specific attributes |

## Event types and their attrs

**`session_start`** — First event in every log file.
- `attrs.copilotVersion`, `attrs.vscodeVersion`

**`user_message`** — The user's input prompt.
- `attrs.content` — the user's message text

**`llm_request`** — One LLM API call.
- `attrs.model` — model ID (e.g. `claude-opus-4.6`, `gpt-5.3-codex`)
- `attrs.inputTokens` — prompt tokens consumed
- `attrs.outputTokens` — completion tokens generated
- `attrs.cachedTokens` — tokens served from cache
- `attrs.ttft` — time to first token (ms)
- `attrs.systemPromptFile`, `attrs.toolsFile` — references to prompt/tool snapshots

**`tool_call`** — A tool invocation.
- `attrs.args` — JSON string of tool arguments
- `attrs.result` — tool output (may be truncated)
- `name` — the tool name (e.g. `read_file`, `run_in_terminal`, `skill`, `runSubagent`)

**`hook`** — Pre/PostToolUse hook execution.
- `name` — `"PreToolUse"` or `"PostToolUse"`
- `attrs.command` — the shell command that ran
- `attrs.resultKind` — `"success"`, `"rejected"`, etc.
- `attrs.output` — hook stdout/stderr

**`child_session_ref`** — Pointer to a child log file (subagent or title generation).
- `attrs.childLogFile` — filename of the child JSONL
- `attrs.childSessionId` — the child session's ID
- `attrs.label` — human-readable label (e.g. `runSubagent-D2C-Planner`)

**`subagent`** — Metadata event inside the child JSONL identifying the agent.
- `attrs.agentName` — agent name
- `dur` — total agent execution time (ms)

**`discovery`** — Skill, agent, hook, or tool discovery events.
- `attrs.category` — `"discovery"`
- `attrs.details` — resolved items and timing

**`turn_start` / `turn_end`** — Marks an agent turn boundary.
- `attrs.turnId` — turn identifier

**`agent_response`** — The agent's response text for a turn.
- `attrs.response` — output text
- `attrs.reasoning` — chain-of-thought (if present)

**`generic`** — Miscellaneous events (customization resolution, etc.).
- `attrs.details` — free-form description
