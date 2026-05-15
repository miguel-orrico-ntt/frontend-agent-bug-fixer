# Report Template — Reference

The full report structure for session analysis. Use this exact template, filling in all sections. If a section has no data (e.g. no subagents), write "None" rather than omitting it.

```markdown
# Session Log Analysis Report

## Session Overview

| Metric | Value |
|--------|-------|
| **Session ID** | `<sid>` |
| **Duration** | ~X minutes (~Yh Zm) |
| **Copilot Version** | X.Y.Z |
| **VS Code Version** | X.Y.Z |
| **Model (main thread)** | `model-name` (N calls) |
| **Total LLM calls (main)** | N |
| **Total input tokens (main)** | N |
| **Total output tokens (main)** | N |
| **Subagent invocations** | N (across M agent roles) |
| **Tool calls (main)** | N total (breakdown) |
| **Skills explicitly loaded** | skill-a (xN), skill-b (xM) |
| **Hooks registered** | N |

---

## Agent/Subagent Pipeline Breakdown

| Agent | Model | LLM Calls | Input Tokens | Output Tokens | Duration | Skills Loaded |
|-------|-------|-----------|-------------|---------------|----------|---------------|
| Main thread | model | N | N | N | Xm | — |
| AgentName (1st) | model | N | N | N | Xm | skill-a, skill-b |
| AgentName (2nd) | model | N | N | N | Xm | skill-a |
| ... | ... | ... | ... | ... | ... | ... |

**Grand total tokens**: ~XM input, ~YK output across all agents.

---

## Pipeline Flow

Describe the sequence of agent invocations. If agents ran in cycles (build → test → review → fix), document the flow with an ASCII diagram:

```
Orchestrator → Planner → Developer → Tester → Reviewer
                                                ↓ (N findings)
                         Developer → Tester → Reviewer (final)
```

---

## Tool Usage Summary

| Tool | Main | Agent1 | Agent2 | ... | Total |
|------|------|--------|--------|-----|-------|
| read_file | N | N | N | ... | N |
| run_in_terminal | N | N | N | ... | N |
| skill | N | N | N | ... | N |
| ... | ... | ... | ... | ... | ... |

---

## Hook Execution Summary

| Hook | Total Executions | Results |
|------|-----------------|---------|
| hook_name | N | success: N, rejected: M |
| ... | ... | ... |

**Total hook executions**: N across all agents.

---

## Skills Usage

This section details every skill loaded during the session, which files were actually read from each skill directory, scripts executed, and the context cost. See `skill-file-analysis.md` for the full reference.

### Overview

| Metric | Value |
|--------|-------|
| **Skills loaded** | N |
| **Total skill file reads** | N (across M unique files) |
| **Total skill context loaded** | ~NK bytes (~XK estimated tokens) |
| **Skills using reference files** | N of M (X%) |
| **Skills with scripts executed** | N |
| **Cross-agent skill sharing** | N skills loaded by >1 agent |

### Per-Skill Breakdown

*(For each loaded skill, ordered by total bytes descending.)*

#### `skill-name` — loaded N time(s) by Agent1, Agent2

| File | Reads | Size | Read By | Purpose |
|------|-------|------|---------|---------|
| `SKILL.md` | 1 | ~XK | Agent1 | Entry point — skill instructions and rules |
| `reference-a.md` | 2 | ~YK | Agent1, Agent2 | Taxonomy and extraction logic |
| `scripts/helper.py` | — | — | Agent1 (exec) | Executed: `python scripts/helper.py tokens` |

**Load cost**: ~ZK bytes total (~WK estimated tokens)
**Scripts executed**: N — `command summary`
**Influence**: Brief assessment of how the skill shaped the output

### Skill File Heatmap

| Skill | SKILL.md | Ref files | Scripts | Total bytes | Agents |
|-------|----------|-----------|---------|-------------|--------|
| `skill-a` | ✓ | 3 | 1 | ~45K | Dev, Tester |
| `skill-b` | ✓ | 0 | 0 | ~12K | Dev, Reviewer |
| ... | ... | ... | ... | ... | ... |

**Total skill context**: ~XK bytes (~YK est. tokens), X% of total input tokens.

---

## Installed Tooling Ecosystem

This section profiles every tool detected in the session — who they are, what they do, what they did, and their influence on results. See `tooling-ecosystem.md` for the full reference.

### Overview

| Metric | Value |
|--------|-------|
| **Total tools installed** | N |
| **Tools actively used** | N (X%) |
| **Dormant tools (never called)** | N (X%) |
| **Tool categories represented** | N |
| **Estimated dormant tool token overhead** | ~NK tokens/call |

### Tools by Category

*(For each category with at least one tool, render a section.)*

#### Category Name (N tools, M active)

| Tool | Status | Calls | Success | Duration | Used By | What It Did |
|------|--------|-------|---------|----------|---------|-------------|
| `tool_name` | active | N | 100% | Xs | Agent1, Agent2 | Brief specific sentence from actual tool_call events |
| `tool_name` | dormant | 0 | — | — | — | Available but never invoked |

### Influence Assessment

| Category | Influence | Evidence |
|----------|-----------|----------|
| Token Optimizers | HIGH / MEDIUM / LOW / NONE | Cached token savings, cache hit rate |
| Code Intelligence | HIGH / MEDIUM / LOW / NONE | Impact checks before edits, regressions prevented |
| Test Runners | HIGH / MEDIUM / LOW / NONE | Test runs, failures, fix loops triggered |
| Linters & Formatters | HIGH / MEDIUM / LOW / NONE | Lint checks, violations caught/auto-fixed |
| Design Tools | HIGH / MEDIUM / LOW / NONE | Figma operations, frames created/updated |
| Project Management | HIGH / MEDIUM / LOW / NONE | Tickets fetched/updated, planning informed |
| Infrastructure | HIGH / MEDIUM / LOW / NONE | Resources provisioned, deployments triggered |
| Code Quality | HIGH / MEDIUM / LOW / NONE | Dead code found, complexity flagged |
| Documentation | HIGH / MEDIUM / LOW / NONE | Doc fetches that informed code generation |
| Language Servers | HIGH / MEDIUM / LOW / NONE | Diagnostics caught before test runs |
| *(other active categories)* | ... | ... |

### Key Tooling Observations

1. **Observation** — what the tooling data reveals about session efficiency
2. **Observation** — which tools were most/least valuable
3. **Observation** — dormant tool overhead and optimisation opportunity

---

## Errors Encountered

| Agent | Error Count | Details |
|-------|------------|---------|
| AgentName | N | brief description |
| ... | ... | ... |

---

## Model Usage Distribution

| Model | Agents Using It | Total LLM Calls | Total Input Tokens | Total Output Tokens |
|-------|----------------|------------------|--------------------|---------------------|
| model-name | Agent1, Agent2 | N | N | N |
| ... | ... | ... | ... | ... |

---

## Key Insights

1. **Insight about efficiency** — observation and implication
2. **Insight about patterns** — what worked, what didn't
3. **Insight about overhead** — hooks, discovery, retries
4. ...

---

## Deliverables Produced

List files created or modified during the session (extract from tool_call events where the tool is `create_file`, `replace_string_in_file`, or `multi_replace_string_in_file`).
```

## Session Comparison (optional)

When the user asks to compare sessions, add this section:

```markdown
## Session Comparison

| Metric | Session 1 | Session 2 | Delta |
|--------|-----------|-----------|-------|
| Duration | Xm | Ym | Z% faster/slower |
| Total LLM calls | N | M | Z% fewer/more |
| Total input tokens | N | M | Z% fewer/more |
| Fix cycle overhead | N calls | M calls | Z% lighter/heavier |
| Tokens per deliverable | N | M | Z% more/less efficient |
```
