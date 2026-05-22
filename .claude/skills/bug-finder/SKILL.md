---
name: bug-finder
description: "DEPRECATED as a standalone skill — use the bug-finder AGENT instead
  (@bug-finder in chat). This skill now serves as a detailed investigation protocol
  reference that the bug-finder agent reads during execution. Do NOT invoke this skill
  directly for bug investigations."
---

# Bug Investigation Protocol Reference

The bug-finder agent reads this file for detailed step-by-step investigation procedures.
The agent body contains the orchestrator-level workflow; this file contains implementation
details for each step.

## CRITICAL RULES (never skip)

1. **ALWAYS use GitNexus tools** — call `gitnexus_query` on the symptom as your FIRST action.
2. **ALWAYS check index freshness** — call `READ gitnexus://repo/{name}/context` first.
3. **ALWAYS dispatch the full pre-built squad** — never attempt a solo investigation.
4. **NEVER skip the code-level investigation** — do not answer from memory.
5. **Ask at most ONE clarifying question** — if the symptom is clear, start immediately.
6. **EXHAUST ALL ROOT CAUSES.** The Reviewer will reject incomplete coverage.
7. **ALWAYS produce a report file** in `.agent-reports/` — even with no code changes.
8. **ALWAYS create a Draft PR** after push.
9. **ALWAYS run validations** (test/lint/build) before committing code changes.

## Status taxonomy

Every investigation ends with one of these statuses:

| Status | Meaning |
|--------|---------|
| `fix_applied` | Root cause found, fix applied, validations pass |
| `analysis_only` | Root cause found but fix not applied (risk/scope) |
| `false_defect` | Investigated behaviour is correct / working as designed |
| `needs_human_input` | Ticket lacks info to proceed (repro steps, logs, env) |
| `blocked_by_risk` | Fix would require structural changes in sensitive domains |

## Risk classification

| Level | Criteria |
|-------|----------|
| `low` | 1–3 files changed, localized, no contract changes, tests pass |
| `medium` | 4–8 files changed, shared logic, indirect impact, partial coverage |
| `high` | >8 files, structural change, public APIs, data/security/permissions/CI |

## Skill dependencies

Read these when indicated:

| Skill | Path | When to read |
|---|---|---|
| `gitnexus-debugging` | `.claude/skills/gitnexus/gitnexus-debugging/SKILL.md` | Always — primary investigation tool |
| `gitnexus-guide` | `.claude/skills/gitnexus/gitnexus-guide/SKILL.md` | If you need the full tool/resource reference |

## Reference files

| Reference | Path | Contains |
|---|---|---|
| GitNexus queries | `references/gitnexus-queries.md` | Query construction rules, patterns by bug category |
| Output examples | `references/output-examples.md` | Complete correct outputs for the report format |
| Report template | `references/report-template.md` | Full markdown templates for Step 5 synthesis report and Step 10a agent report file |

---

## Step 1 — Gather the symptom (max 1 question)

Extract from the user's message:
- **What breaks?** (error message, wrong output, UI glitch, data corruption)
- **When does it break?** (always / intermittently / after a specific action / since a deploy)
- **Any known scope?** (specific feature, endpoint, file, or user action)

If you can extract all three → proceed directly to Step 1b.
If critical info is missing → ask exactly ONE focused question, then proceed.
NEVER ask multiple questions.

---

## Step 1b — Validate ticket quality

Before investigating, check if the ticket has enough information:
- Does it describe **what** is wrong?
- Does it describe **when/how** to reproduce?
- Does it include relevant context? (environment, logs, user action)

**If ticket is too vague** (missing 2+ of the above):
- Set status: `needs_human_input`
- Skip investigation, go directly to Step 6 (report + push + PR).

**If ticket describes expected behavior as a bug:**
- Verify with GitNexus that the code implements the described behavior intentionally.
- If confirmed: set status `false_defect`, skip to Step 6.

**Otherwise:** Proceed to Step 1c.

---

## Step 1c — Locate and access the code

> **⚠️ NEVER GUESS THE CODEBASE. ALWAYS ASK THE USER IF NOT EXPLICITLY STATED.**

1. Check if the user **explicitly** named a repo URL, folder path, or project name.
2. If NOT explicitly stated → **STOP and ASK** via `vscode/askQuestions`. Do NOT scan ADO repos and pick one.
3. If code is already in the workspace (user confirmed) → note the path.
4. If user provided a repo URL → clone into `./codebase/<repo-name>` (never into workspace root).
5. If clone fails or user can't provide access → STOP.

---

## Step 2 — Index the code and map symptom via GitNexus

**MANDATORY. Do not skip.**

### 2a. Resolve the active repo name

Call `mcp_gitnexus_list_repos` — this never errors regardless of how many repos are indexed.
Match the result against the current workspace folder name to identify the active repo. Store it as `GITNEXUS_REPO`.

**Always pass `repo: GITNEXUS_REPO` to every subsequent GitNexus tool call.** This prevents the multi-repo disambiguation error from surfacing to the user.

### 2b. Run GitNexus indexing on the target codebase

Run the indexer **from the target codebase folder** (the confirmed workspace path or `./codebase/<repo-name>`):
```bash
cd <path-to-target-codebase>
npx gitnexus analyze
```
The `cd` is critical — GitNexus indexes the current working directory.
Wait for completion. If it fails, STOP and report the error.

### 2c. Query for suspect symbols
```
gitnexus_query({query: "<symptom keywords or error text>"})
```
Extract: related processes, suspect symbols, module boundaries.

### 2d. Trace suspect context
For each top suspect (max 3):
```
gitnexus_context({name: "<suspect symbol>"})
```
Record: callers, callees, which execution flows it belongs to.

### 2e. Trace execution flow
```
READ gitnexus://repo/{name}/process/{processName}
```
Or for non-obvious chains:
```
gitnexus_cypher({query: "MATCH path = (a)-[*..5]->(b) WHERE a.name = '<symbol>' RETURN path"})
```

---

## Step 3 — Write the task brief and dispatch the squad

### 3a. Write the task brief

Write to `/memories/session/bugfix-task-brief.md`:

```markdown
# Bug Investigation Brief — <short title>

## Bug Source
ADO #<id> / User description

## Symptom
<user's original description, verbatim>

## Expected Behavior
<what should happen instead>

## GitNexus Initial Findings
### Relevant Execution Flows
- <flow>: <description>

### Key Symbols
- <symbol>: <role in the bug>

## Suspected Scope
- Modules: <list>
- Layers: <list>
- Cross-boundary: <yes/no>

## Working Branch
fix/bug-<id>
```

### 3b. Dispatch the pre-built BugFix squad

The squad is pre-configured under `.github/agents/`. Always dispatch ALL agents:

| Step | Agent | Mode | Reads | Writes |
|------|-------|------|-------|--------|
| ① | `BugFix-Planner` | serial | task-brief | `bugfix-investigation-plan.md` |
| ② | `BugFix-CodeTracer` | parallel | task-brief + plan | `bugfix-trace-results.md` |
| ② | `BugFix-DataFlowAnalyzer` | parallel | task-brief + plan | `bugfix-dataflow-results.md` |
| ③ | `BugFix-Reviewer` | serial, zero-context | review-input only | `bugfix-review-verdict.md` |

**IMPORTANT:** Never skip agents for "simple" bugs. Time is not a constraint — thoroughness is.

### 3c. Prepare Reviewer input

Before invoking the Reviewer, write `/memories/session/bugfix-review-input.md`:

```markdown
# Review Input

## Original Bug Description
<verbatim from Step 1>

## Proposed Root Cause(s)
1. <cause> — File: <path>, Function: <name>, Line: <range>
2. ...

## Proposed Fix
- <what will change, in plain English>
- Files affected: <list>
- Nature of change: <localized / cross-file / structural>
```

The Reviewer receives ONLY this file — it does NOT read the plan, trace results, or
data flow results. It independently verifies coverage from scratch.

### 3d. Handle the Reviewer verdict

| Verdict | Action |
|---------|--------|
| **APPROVE** | Proceed to Step 4 |
| **INCOMPLETE** | Re-dispatch CodeTracer/DataFlowAnalyzer for uncovered gaps; update fix proposal; re-invoke Reviewer (max 3 iterations) |
| **REJECT** | Report blocking issues to user; do not apply the fix |

---

## Step 4 — Risk assessment and decision

Evaluate the proposed fix against the 3-tier risk model:

| Check | Low | Medium | High |
|-------|-----|--------|------|
| Files | 1–3 | 4–8 | >8 |
| Scope | Single module | Cross-module | Cross-service |
| Contracts | Unchanged | Internal only | Public APIs |
| Tests | Full coverage | Partial | None/broken |

**Decision:**
- Low/Medium → status `fix_applied`, apply fix.
- High → status `blocked_by_risk`, skip fix, go to Step 6.
- Structural (new endpoints/tables/services) → status `analysis_only`, go to Step 6.

---

## Step 5 — Run validations

After applying the fix, run available validations:
```bash
dotnet build
dotnet test
```

If validations fail after 1 retry: revert fix, set status `analysis_only`, go to Step 6.

---

## Step 6 — Report, push, Draft PR

This step runs for ALL statuses (including early exits like `false_defect`).

### 6a. Write report file

Create `.agent-reports/<ticket-id>-analysis.md`:

```markdown
# Agent Report — <ticket-id>

## Metadata
- Ticket: <ticket-id>
- Branch: fix/bug-<id>
- Status: <status>
- Risk: <low | medium | high>
- Code changed: <true | false>
- Recommended action: <approve_pr | close_ticket | request_info | assign_to_human>

## Ticket Summary
<problem reported>

## Classification
<Bug / false defect / unclear / risk blocked>

## Analysis
<what was analysed>

## Root Cause
<cause or N/A>

## Changes Made
<files changed or "No code changes">

## Validation
- dotnet build: <pass/fail/skipped>
- dotnet test: <pass/fail/skipped>

## Deltas
<diff summary or "No diff">

## Risks
<residual risks>

## Recommendation
<action for Tech Lead>
```

### 6b. Commit and push

```bash
git add -A
git commit -m "<prefix>(bug-<id>): <description>"
git push origin fix/bug-<id>
```

### 6c. Create Draft PR (ADO MCP)

```
mcp_ado_repo_create_pull_request({
  repositoryId: "<repo-name>",
  project: "<project-name>",
  sourceRefName: "refs/heads/fix/bug-<id>",
  targetRefName: "refs/heads/main",
  title: "[Agent][<ticket-id>][<status>] <description>",
  description: "<content of .agent-reports/<ticket-id>-analysis.md, max 4000 chars>",
  isDraft: true,
  labels: ["agent-generated", "<status-label>", "risk-<level>"],
  workItems: "<ticket-id-number>"
})
```

**CRITICAL — description formatting:** Pass the `description` as a multiline string with **real newline characters**. Never pass a single-line string with `\n` escape sequences — they render as literal text in the ADO PR UI, not as line breaks.

Status labels: `fix-applied` / `analysis-only` / `false-defect` / `needs-human-input` / `blocked-by-risk`
Risk labels: `risk-low` / `risk-medium` / `risk-high`

### 6d. Update ADO ticket

```
mcp_ado_wit_update_work_items_batch({
  updates: [{
    id: <ticket-id-number>,
    op: "Add",
    path: "/fields/System.History",
    value: "Agent investigation complete. Status: <status>. PR: <pr-url>\n\n<summary>",
    format: "Markdown"
  }]
})
```

---

## Root cause report (always output to chat)

```markdown
## Root cause
- <file + function + what is wrong> (≤5 bullets per cause)

## Why users see this
<causal chain in ≤3 sentences>

## Suspect location
File: <exact path>
Function: <name>
Line: <range>
```

---

## Degraded mode (GitNexus unavailable)

If GitNexus MCP tools are not available:

1. **State your INTENDED GitNexus calls** — write out what you would call.
2. **Perform whatever investigation IS possible** — file search, grep.
3. **Produce the root cause report** based on symptom analysis.
4. **Mark hypothetical findings** — prefix with "Hypothesis:" where unverified.
5. **Do not proceed to fix** — mark investigation as incomplete.

---

## Output rules

- Use bullet points and tables. Avoid lengthy prose.
- Root cause: ≤5 bullets per cause.
- "Why users see this": ≤3 sentences.
- Total report must fit in one screen.
- Distinguish BUG (code exists but wrong) from FEATURE GAP (not implemented).

