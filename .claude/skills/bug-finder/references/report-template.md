# Bug Report Template

Full template for `.agent-reports/<ticket-id>-analysis.md`.
Used in Step 5 (inline synthesis) and Step 10a (file write) of the bug-finder workflow.

> **Code snippet rule:** For every `Buggy code:` and `Required Code Changes` block,
> copy the **exact lines from the source file** — do NOT paraphrase or reconstruct from memory.
> Re-read the file at the identified line range immediately before writing the report.
> For the "Fixed" blocks, use the exact code that was (or will be) applied as the fix.

---

```markdown
# Agent Report — <ticket-id>

## Metadata

| Attribute | Detail |
|-----------|--------|
| **Ticket** | <ticket-id> |
| **Branch** | fix/bug-<id> |
| **Status** | <fix_applied / analysis_only / false_defect / needs_human_input / blocked_by_risk> |
| **Risk** | <low / medium / high> |
| **Code changed** | <true / false> |
| **Approach** | <Solo / Squad — reason> |
| **Recommended action** | <approve_pr / close_ticket / request_info / assign_to_human> |

## Ticket Summary
<Brief description of the problem reported>

## Classification
<Bug / false defect / unclear / risk blocked>

## Symptom-to-Cause Map
| # | Symptom | Root cause | Mechanism |
|---|---------|------------|-----------|
| 1 | <what user sees> | Causa N | write-then-revert / publish-before-persist / status-drift / ... |
| 2 | ... | ... | ... |

## Analysis
<What was analysed and where — key symbols, flows, boundaries crossed>

---

## Root Causes

### Causa 1 (PRIMARY) — <short title>

**File:** `<exact path>`
**Function:** `<name>`, Lines: <range>
**Explains symptoms:** #N

**What is wrong:** <narrative explanation of the bug — 2-4 sentences describing the design
assumption that is incorrect and why it breaks under the reported conditions>

**Buggy code:**
```csharp
// Lines <range>: <comment describing what this block does wrong>
<exact copy of the defective code block, with inline comments marking the defect>
// ← BUG: <one-line annotation of what is wrong here>
```

---

### Causa 2 — <short title> (if applicable)

**File:** `<exact path>`
**Function:** `<name>`, Lines: <range>
**Explains symptoms:** #N

**What is wrong:** <narrative explanation>

**Buggy code:**
```csharp
// Lines <range>:
<exact copy of the defective code block>
// ← BUG: <annotation>
```

---

## Execution Flow

Show WHAT happens and WHEN, relative to DB commits and event publishes:

```
1. <trigger action>
2. <function called> → <result>
3. <async op or external call> → <result>
   ⚠️ <defect pattern if any — e.g. write-then-revert, status-drift>
4. <event published> — timing: BEFORE DB commit  ← publish-before-persist if applicable
5. <revert / overwrite block> — discards result of step 3
6. DB saved with <value> — inconsistent with step 4
```

## Log Evidence
| Log | Timestamp | Value / Result | Confirms |
|-----|-----------|----------------|----------|
| <source> | <time> | <value> | <what this log proves> |

("No logs provided — analysis based on static code trace." if none available)

## External System Notes
<Any scoring engine / Appian / third-party behavior relevant but out of scope.
For each: system name, observed behavior, why it is out of scope, who owns it.>

---

## Required Code Changes

### Fix 1 — <short title> (addresses Causa N)

**File:** `<exact path>`
**Replace lines <range>:**

```csharp
// CURRENT CODE (lines <range>):
<exact copy of the code to be replaced>
```

**With:**

```csharp
// FIXED CODE:
<exact replacement code, fully compilable, with inline comments explaining each change>
```

**Why this fix works:** <1-2 sentences explaining the mechanism of the fix>

---

### Fix 2 — <short title> (addresses Causa N) — if applicable

**File:** `<exact path>`
**Replace lines <range>:**

```csharp
// CURRENT CODE:
<code to replace>
```

**With:**

```csharp
// FIXED CODE:
<replacement>
```

**Why this fix works:** <explanation>

---

## Unit Tests

### Existing tests to update
| Test | File | Change needed |
|------|------|---------------|
| `<TestMethodName>` | `<file path>` | <what assertion to update and why> |

### New tests to add
| Test name | Scenario | Expected outcome |
|-----------|----------|-----------------|
| `<TestMethodName>` | <setup: given X when Y> | <then Z — what the fixed code should produce> |

---

## Impact Assessment

| Change | Risk | Blast radius | Notes |
|--------|------|--------------|-------|
| Fix 1 | LOW/MEDIUM/HIGH | <files / contracts / consumers affected> | <any caveats> |
| Fix 2 | LOW/MEDIUM/HIGH | <files / contracts / consumers affected> | <any caveats> |

## Validation
Commands executed:
- dotnet build: <pass/fail/skipped>
- dotnet test: <pass/fail/skipped>
- Static analysis: <no errors / errors found>

## Recommendation
<Action recommended for the Tech Lead. Include: approve PR + run CI, or specific follow-up
items such as integration tests, scoring engine investigation, downstream consumer verification.>
```
