---
name: copilot-hooks
description: >
  Build, review, and debug GitHub Copilot hook configurations for both repository-level JSON
  hooks and agent-scoped frontmatter hooks. Use this skill when a user explicitly asks to
  create, edit, debug, or understand Copilot hooks — including PreToolUse/PostToolUse policies,
  session hooks, audit logging, tool allow/deny enforcement, CLI hooks, VS Code agent hooks,
  hook payloads, or hook configuration syntax.
  NOT for: casual mentions of hooks in unrelated discussions; general agent creation (use
  copilot-custom-agent); MCP server setup.
---

# Copilot Hooks Skill

Use this skill to design and implement robust hook systems for GitHub Copilot.

This skill is intentionally split across reference files. Read only what you need:

| File | When to read it |
|---|---|
| `references/quickstart.md` | You need a fast path from request to working config |
| `references/config-by-surface.md` | You need JSON config syntax for repo-level hooks |
| `references/agent-frontmatter.md` | You need agent-scoped hooks in `.agent.md` frontmatter |
| `references/hook-events.md` | You need event names, behavior, and allow/deny capabilities |
| `references/payloads.md` | You need exact input/output payload contracts |
| `references/compatibility.md` | You need VS Code vs CLI support mapping |
| `references/examples.md` | You need copy-ready examples and composition patterns |

## Workflow

### Quick path (most requests)

For straightforward hook requests, read `references/quickstart.md` and produce a working
configuration directly. Skip the detailed steps below.

### Detailed path (complex or multi-surface setups)

1. **Surface** — Identify the execution surface:
   - Repository-level hooks JSON
   - Agent-scoped hooks in frontmatter
   - Both (global guardrails plus agent-specific behavior)
2. **Events** — Pick the event set from `references/hook-events.md`.
3. **Config** — Build configuration using the appropriate reference:
   - Repo-level → `references/config-by-surface.md`
   - Agent-scoped → `references/agent-frontmatter.md`
4. **Payloads** — Validate payload assumptions against `references/payloads.md`.
5. **Safety** — Add timeouts and fail-safe behavior (deny only when confident).
6. **Keep it simple** — Scripts must be short and deterministic; hooks are synchronous
   and block execution.

## Output expectations

When creating or editing hooks, produce:

1. Configuration files with clear event grouping.
2. Script stubs or script updates for each hook.
3. A short compatibility note (what works in VS Code, CLI, or both).
4. A payload contract summary for each configured event.

## Guardrails

- Prefer explicit, reviewable logic over opaque shell one-liners.
- Prefer a single `command` by default.
- Prefer `python3` in command examples for cross-platform usage.
- Do not assume one runtime payload shape; support documented and observed variants.
- For deny decisions, always include a human-readable reason.
- Avoid project-specific naming unless the user explicitly requests it.
