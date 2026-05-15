<!-- gitnexus:start -->
# GitNexus — Code Intelligence

This project is indexed by GitNexus as **agent-bug-fixer** (12992 symbols, 31471 relationships, 163 execution flows). Use the GitNexus MCP tools to understand code, assess impact, and navigate safely.

> If any GitNexus tool warns the index is stale, run `npx gitnexus analyze` in terminal first.

## Always Do

- **MUST run impact analysis before editing any symbol.** Before modifying a function, class, or method, run `gitnexus_impact({target: "symbolName", direction: "upstream"})` and report the blast radius (direct callers, affected processes, risk level) to the user.
- **MUST run `gitnexus_detect_changes()` before committing** to verify your changes only affect expected symbols and execution flows.
- **MUST warn the user** if impact analysis returns HIGH or CRITICAL risk before proceeding with edits.
- When exploring unfamiliar code, use `gitnexus_query({query: "concept"})` to find execution flows instead of grepping. It returns process-grouped results ranked by relevance.
- When you need full context on a specific symbol — callers, callees, which execution flows it participates in — use `gitnexus_context({name: "symbolName"})`.

## Never Do

- NEVER edit a function, class, or method without first running `gitnexus_impact` on it.
- NEVER ignore HIGH or CRITICAL risk warnings from impact analysis.
- NEVER rename symbols with find-and-replace — use `gitnexus_rename` which understands the call graph.
- NEVER commit changes without running `gitnexus_detect_changes()` to check affected scope.

## Resources

| Resource | Use for |
|----------|---------|
| `gitnexus://repo/agent-bug-fixer/context` | Codebase overview, check index freshness |
| `gitnexus://repo/agent-bug-fixer/clusters` | All functional areas |
| `gitnexus://repo/agent-bug-fixer/processes` | All execution flows |
| `gitnexus://repo/agent-bug-fixer/process/{name}` | Step-by-step execution trace |

## CLI

| Task | Read this skill file |
|------|---------------------|
| Understand architecture / "How does X work?" | `.claude/skills/gitnexus/gitnexus-exploring/SKILL.md` |
| Blast radius / "What breaks if I change X?" | `.claude/skills/gitnexus/gitnexus-impact-analysis/SKILL.md` |
| Trace bugs / "Why is X failing?" | `.claude/skills/gitnexus/gitnexus-debugging/SKILL.md` |
| Rename / extract / split / refactor | `.claude/skills/gitnexus/gitnexus-refactoring/SKILL.md` |
| Tools, resources, schema reference | `.claude/skills/gitnexus/gitnexus-guide/SKILL.md` |
| Index, status, clean, wiki CLI commands | `.claude/skills/gitnexus/gitnexus-cli/SKILL.md` |

<!-- gitnexus:end -->

---

# BugFix Squad

Pre-configured squad for systematic bug investigation and fix. Invoked via `@bug-finder`.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  bug-finder (Orchestrator)                                  │
│  .claude/agents/bug-finder.agent.md                         │
│  Workflow:                                                  │
│    ticket → branch → validate → squad → risk → fix →       │
│    validate → report → push → Draft PR → update ticket     │
├─────────────────────────────────────────────────────────────┤
│  Dispatches (in order):                                     │
│                                                             │
│  ① BugFix-Planner         (serial)                         │
│     Maps suspects via GitNexus                              │
│                                                             │
│  ② BugFix-CodeTracer      ┐                                │
│  ② BugFix-DataFlowAnalyzer┘ (parallel)                     │
│     Trace call chains + data flows                          │
│                                                             │
│  ③ BugFix-Reviewer        (serial, zero-context)           │
│     Independent verification — maximally demanding          │
└─────────────────────────────────────────────────────────────┘
```

## Agents

| Agent | Location | Role | Context |
|-------|----------|------|---------|
| bug-finder | `.claude/agents/bug-finder.agent.md` | Orchestrator | Full workflow driver |
| BugFix-Planner | `.claude/agents/BugFix-Planner.agent.md` | Investigation planner | Uses GitNexus to map suspects |
| BugFix-CodeTracer | `.claude/agents/BugFix-CodeTracer.agent.md` | Call chain tracer | Reads source code hop-by-hop |
| BugFix-DataFlowAnalyzer | `.claude/agents/BugFix-DataFlowAnalyzer.agent.md` | Data flow tracer | Traces data across boundaries |
| BugFix-Reviewer | `.claude/agents/BugFix-Reviewer.agent.md` | Independent verifier | **Zero prior context** — validates independently |

## Status Taxonomy

| Status | Meaning |
|--------|---------|
| `fix_applied` | Root cause found, fix applied, validations pass |
| `analysis_only` | Root cause found but fix not applied (risk/scope) |
| `false_defect` | Behaviour is correct / working as designed |
| `needs_human_input` | Ticket lacks info (repro steps, logs, env) |
| `blocked_by_risk` | Fix requires structural changes in sensitive domains |

## Risk Classification

| Level | Criteria |
|-------|----------|
| `low` | 1–3 files, localized, no contract changes, tests pass |
| `medium` | 4–8 files, shared logic, indirect impact |
| `high` | >8 files, structural, public APIs, security/data |

## Deliverables (every investigation)

1. **Report file**: `.agent-reports/<ticket-id>-analysis.md` (committed to branch)
2. **Draft PR**: `[Agent][<ticket-id>][<status>] <description>` with labels
3. **ADO comment**: Investigation summary + PR link

## Shared Memory (per investigation)

All agents read/write under `/memories/session/`:
- `bugfix-task-brief.md` — Investigation brief (written by Orchestrator)
- `bugfix-investigation-plan.md` — Plan (written by Planner)
- `bugfix-trace-results.md` — Call chain traces (written by CodeTracer)
- `bugfix-dataflow-results.md` — Data flow analysis (written by DataFlowAnalyzer)
- `bugfix-review-input.md` — Review input (written by Orchestrator, read by Reviewer)
- `bugfix-review-verdict.md` — Verdict (written by Reviewer)

## Hooks

- **Branch Guard** (`.claude/hooks/scripts/branch_guard.py`): PreToolUse hook that blocks pushes to main/master/develop and force pushes.

## Iteration Protocol

The Reviewer may return INCOMPLETE, triggering re-investigation of gaps (max 3 iterations). This ensures no root cause is missed.