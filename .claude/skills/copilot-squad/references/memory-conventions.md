# Memory Conventions

All squads scaffolded by the squad-creator skill follow these memory-file conventions.
Consistent paths let agents find each other's output without hard-coded coordination.

---

## File Layout

```
/memories/
└── session/
    ├── task-brief.md       ← Orchestrator writes before invoking any agent
    ├── plan.md             ← Planner writes after codebase research
    ├── status.md           ← All agents append progress lines (shared log)
    ├── <agent>-output.md   ← Each specialist writes its own output file
    ├── review-a.md         ← ReviewerA sub-agent staging file (not the final report)
    ├── review-b.md         ← ReviewerB sub-agent staging file (not the final report)
    └── review.md           ← Reviewer parent writes the merged consolidated report
```

> **Multi-squad sessions:** If multiple squads run in the same session, prefix all
> memory paths with the squad name to avoid collisions:
> `/memories/session/<SquadName>-plan.md`, `/memories/session/<SquadName>-status.md`, etc.

### Naming convention for specialist output files

Use the agent's display name, lowercased, with hyphens:
- `BackendDeveloper` → `backend-developer-output.md`
- `FrontendDeveloper` → `frontend-developer-output.md`
- `TestEngineer` → `test-output.md`
- `DataEngineer` → `data-engineer-output.md`

---

## Status Log Format (`status.md`)

The status log is **append-only**. Every agent appends a line when it starts, finishes,
or hits a blocker. The Orchestrator reads it to report progress to the user.

### Status line format

```
⏳ <AgentName> — started — <brief task description>
✅ <AgentName> — done — <one sentence summary of output>
🚫 <AgentName> — blocked — <reason>
```

### Example `status.md`

```
⏳ ApiService-Orchestrator — started — coordinating: add currency conversion feature
⏳ ApiService-Planner — started — planning: add currency conversion feature
✅ ApiService-Planner — done — plan written to /memories/session/plan.md
⏳ ApiService-BackendDeveloper — started — implementing: CurrencyConverter service
⏳ ApiService-FrontendDeveloper — started — implementing: currency selector UI
✅ ApiService-BackendDeveloper — done — CurrencyConverter service and API endpoint created
✅ ApiService-FrontendDeveloper — done — currency selector component added to checkout page
⏳ ApiService-TestEngineer — started — writing tests
✅ ApiService-TestEngineer — done — 12 tests written, all passing
⏳ ApiService-Reviewer — started — invoking dual-model review
⏳ ApiService-ReviewerA — started — adversarial technical & security review
⏳ ApiService-ReviewerB — started — adversarial design & convention review
✅ ApiService-ReviewerA — done — findings written to /memories/session/review-a.md
✅ ApiService-ReviewerB — done — findings written to /memories/session/review-b.md
✅ ApiService-Reviewer — done — PASS: 2 minor suggestions
✅ ApiService-Orchestrator — done — all agents finished
```

---

## Task Brief Format (`task-brief.md`)

The Orchestrator writes this before invoking any agent. Structure:

```markdown
## Task Summary
<1–2 sentences describing exactly what must be delivered>

## Scope
<what is in scope / out of scope>

## Agents Required
- <SquadName>-Planner (always)
- <SquadName>-<SpecialistA> (reason)
- <SquadName>-<SpecialistB> (reason)
- <SquadName>-Reviewer (always)

## Key Constraints
<project-specific coding rules or conventions that apply to this task>

## Open Questions / Answers
<clarifications from the user, or "none">
```

---

## Plan Format (`plan.md`)

The Planner writes this after researching the codebase. Structure:

```markdown
## Task Summary
## Files to Create / Modify
<full paths, one per line>

## Implementation Steps
### <Step group name (e.g., "Backend", "Frontend", "Database")>
- [ ] <Concrete action with file path and what to write>

## Test Steps
- [ ] <Test scenario with file and expected behaviour>

## Open Questions / Blockers
<Any unresolved decisions or missing prerequisites>
```

---

## Specialist Output Format (`<agent>-output.md`)

Each specialist writes this when it finishes. Required sections:

```markdown
## Summary
<One paragraph: what was done>

## Files Created / Modified
- `<full path>` — <one-line description of change>

## Testing Required
- <Scenario the TestEngineer should cover>

## Deviations from Plan
<Any divergences from plan.md, with reasons — or "none">
```

---

## Review Formats

### Staging files (`review-a.md`, `review-b.md`)

Each reviewer sub-agent writes independently to its own staging file. These are internal
to the Reviewer — the Orchestrator never reads them directly.

```markdown
## <ReviewerA|ReviewerB> Findings (<model name>)
PASS ✅ | NEEDS FIXES ⚠️ | FAIL ❌

## Findings
### <Finding title> — Critical | Major | Minor | Suggestion
- **File**: `<path#line>`
- **Issue**: <description>
- **Fix**: <what to change>
- **Owner agent**: <SpecialistName that wrote this file>
```

### Consolidated report (`review.md`)

Only the Reviewer parent writes this, after merging both staging files.

```markdown
## Review Summary
PASS ✅ | NEEDS FIXES ⚠️ | FAIL ❌

## Findings
### <Finding title> — Critical | Major | Minor | Suggestion  [🔁 both | 🅰 ReviewerA only | 🅱 ReviewerB only]
- **File**: `<path#line>`
- **Issue**: <description>
- **Fix**: <what to change>
- **Owner agent**: <SpecialistName that wrote this file>
```

**Verdict rules:**
- **PASS** — no Critical or Major findings
- **NEEDS FIXES** — Major findings present, no Critical
- **FAIL** — Critical findings present

**Merge rules:**
- Same issue in both reports → one entry tagged 🔁 (independently flagged raises confidence)
- Severity disagrees → use the **higher** severity; never downgrade during merge
- Unique findings → include unchanged, tagged 🅰 or 🅱

---

## Parallel Agent Pattern

When two specialists are independent (read the same plan, write to different output
files), the Orchestrator invokes them in the same turn. In the Orchestrator body:

```markdown
Invoke <SquadName>-BackendDeveloper and <SquadName>-FrontendDeveloper **in the same
turn** — they both read `/memories/session/plan.md` and write to separate output files,
so they are fully independent. After both complete, read their output files before
proceeding to <SquadName>-TestEngineer.
```

This is the standard parallel pattern for full-stack squads where backend and frontend
changes do not depend on each other within a single feature.
