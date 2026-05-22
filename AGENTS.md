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
│    ticket → branch → validate → [parallel dispatch] →       │
│    synthesize → review → risk → fix → validate →            │
│    report → push → Draft PR                                 │
├─────────────────────────────────────────────────────────────┤
│  Dispatches in parallel:                                    │
│                                                             │
│  ① BugFix-Investigator      (parallel)                     │
│     Maps suspects, traces call chains and data flows        │
│     Proposes fix in plain English                           │
│                                                             │
│  ① BugFix-DocAnalyst        (parallel)                     │
│     Fetches ADO user stories, reads technical docs          │
│     Produces expected-behaviour brief per spec              │
│                                                             │
│  Both complete → Orchestrator synthesizes                   │
│                                                             │
│  ② BugFix-Reviewer          (serial, zero-context)         │
│     Receives code findings + doc brief combined             │
│     Independent verification — maximally demanding          │
└─────────────────────────────────────────────────────────────┘
```

## Agents

| Agent | Location | Role | Context |
|-------|----------|------|---------|
| bug-finder | `.claude/agents/bug-finder.agent.md` | Orchestrator | Full workflow driver |
| BugFix-Investigator | `.claude/agents/BugFix-Investigator.agent.md` | Code investigator | Maps suspects, traces call chains + data flows, proposes fix |
| BugFix-DocAnalyst | `.claude/agents/BugFix-DocAnalyst.agent.md` | Spec analyst | Fetches ADO user stories + reads tech docs, produces expected-behaviour brief |
| BugFix-Reviewer | `.claude/agents/BugFix-Reviewer.agent.md` | Independent verifier | **Zero prior context** — validates fix against code AND spec |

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

1. **Report file**: `.agent-reports/<ticket-id>-analysis.md` (local only — excluded from git)
2. **Draft PR on GitHub**: `[Agent][<ticket-id>][<status>] <description>` with labels

## Shared Memory (per investigation)

All agents read/write under `/memories/session/`:
- `bugfix-task-brief.md` — Investigation brief (written by Orchestrator, read by Investigator + DocAnalyst + Reviewer)
- `bugfix-investigation-results.md` — Code findings: symptoms, root causes, data flow analysis, proposed fix (written by Investigator)
- `bugfix-doc-brief.md` — Spec findings: expected behaviour per ADO user stories + tech docs, spec vs symptom alignment (written by DocAnalyst)
- `bugfix-review-input.md` — Review input combining code findings + doc brief (written by Orchestrator, read by Reviewer)
- `bugfix-review-verdict.md` — Verdict (written by Reviewer)

## Hooks

- **Branch Guard** (`.claude/hooks/scripts/branch_guard.py`): PreToolUse hook — allowlist approach. Only permits operations on `fix/bug-*` branches. Blocks pushes to any other branch (main, master, develop, release/*, etc.) and blocks force push unconditionally.

## Iteration Protocol

The Reviewer may return INCOMPLETE, triggering re-investigation of gaps (max 3 iterations). This ensures no root cause is missed.