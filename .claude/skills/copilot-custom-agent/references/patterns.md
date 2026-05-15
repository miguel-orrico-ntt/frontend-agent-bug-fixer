# Common Patterns

---

## Pattern 1: Single-Agent Orchestrator with Natural-Language Subagents

A single agent coordinates the full workflow by delegating steps to anonymous
subagents using natural language. No extra `.agent.md` files are needed.

> **Need named specialist agents (Planner, Implementer, CodeReviewer) each with their
> own tools and models?** That is a squad — use the `copilot-squad` skill instead.

### feature-engineer.agent.md

```yaml
---
name: FeatureEngineer
description: Plans and implements a feature end-to-end. Start every task here.
argument-hint: Describe the feature or change you want to make.
target: vscode
model: Claude Sonnet 4.6 (copilot)
tools: ['search', 'read', 'edit', 'execute/runInTerminal', 'vscode/memory', 'agent', 'vscode/askQuestions']
handoffs:
  - label: Start over
    agent: FeatureEngineer
    prompt: The task is complete. Describe the next feature to work on.
    send: false
---

You are the **FeatureEngineer**. You plan, implement, and review features end-to-end.

## Workflow

1. Use `vscode/askQuestions` to clarify the task if it is ambiguous.
2. Write a task brief to `/memories/session/task-brief.md` via `vscode/memory`.

3. **Explore (subagent):** Use a subagent: "Read the task brief at
   /memories/session/task-brief.md. Explore the codebase and produce a step-by-step
   implementation plan. Save it to /memories/session/plan.md."

4. **Implement:** Read `/memories/session/plan.md`. Implement every step exactly as
   specified. Run the build after all changes.

5. **Review (parallel subagents):** Invoke two subagents in the same turn:
   - "Review all changed files for logic errors, edge cases, and type issues.
     Save findings to /memories/session/review-correctness.md."
   - "Review all changed files for OWASP Top 10 vulnerabilities.
     Save findings to /memories/session/review-security.md."

6. Read both review files. If any finding is Critical or Major, fix it and repeat step 5.
```

---

## Pattern 2: Using `vscode/memory` for Context Handoff

`vscode/memory` provides a persistent key-value file store at `/memories/`.
It survives across conversations and is the standard way to pass context between agents.

### Writing memory

In the agent body, instruct the agent to write its outputs:

```markdown
After completing your analysis, write your findings to `/memories/session/analysis.md`
using the `vscode/memory` tool. Include:
- Files examined
- Key observations
- Recommended changes
```

### Reading memory

In a downstream agent, instruct it to read first:

```markdown
Before doing anything else, read `/memories/session/analysis.md` using `vscode/memory`.
Treat its contents as your primary instruction source.
```

### Memory path conventions

| Path | Purpose |
|---|---|
| `/memories/session/task-brief.md` | Orchestrator writes the task scope |
| `/memories/session/plan.md` | Planner writes the implementation plan |
| `/memories/session/<agent>-output.md` | Specialist (implementing agent) writes what it changed |
| `/memories/session/review.md` | Code reviewer writes its findings |
| `/memories/` | User preferences, reusable notes (survives sessions) |
| `/memories/repo/` | Repository-scoped facts |

> For the full memory file layout, status log format, and all output file formats used in
> VS Code squads, see `copilot-squad/references/memory-conventions.md`.

---

## Pattern 3: Using `vscode/askQuestions`

`vscode/askQuestions` displays a structured questions carousel in the VS Code chat UI.
Use it at the start of an agent's workflow when the user's request could be ambiguous.

### In the agent body

```markdown
## Step 1 — Clarify

If anything about the task is ambiguous, use `vscode/askQuestions` to ask only what
you truly need to know. For example:
- Is this change backend-only, frontend-only, or full-stack?
- Should the new endpoint be authenticated?

Do not ask questions whose answers are already apparent from the task description.
```

### Best practices

- Ask at most 3–4 questions at once; batching is fine, interrogating the user is not.
- Only ask what will materially change what you do next.
- Never ask questions that can be answered by reading the codebase.
- Chain `vscode/askQuestions` in the `tools` list with `vscode/memory` if you need to
  preserve answers for downstream agents.
- **CLI agents:** use `ask_user` instead. The semantics are identical — blocking question
  to the user — but `ask_user` is the CLI tool name; `vscode/askQuestions` is VS Code-only.

---

## Pattern 4: Handoff Chains

Handoffs create guided sequential workflows. After the agent's response, buttons appear
to let the user move to the next step.

```yaml
handoffs:
  # Offered when planning is done — moves to implementation
  - label: Start Implementation
    agent: <SquadName>-Implementer    # squad agents carry a prefix — see copilot-squad skill
    prompt: The plan is approved. Implement all changes described in /memories/session/plan.md.
    send: false      # user reviews prompt before it's sent

  # Offered when implementation is done — auto-starts review
  - label: Review Code
    agent: <SquadName>-CodeReviewer   # squad agents carry a prefix — see copilot-squad skill
    prompt: Review all changed files for correctness and security.
    send: true       # review starts automatically
```

**When to use `send: true`**: safe, non-destructive next steps that the user is
expected to always approve (e.g., review, run tests). Don't use `send: true` for
steps that modify files or deploy anything.

---

## Pattern 5: Natural Language Subagent Invocation

No custom agent files are required. Subagents are invoked entirely through natural
language — just describe the tasks and the platform handles the delegation.

### VS Code — ad-hoc subagents (no `.agent.md` needed)

In an agent body or prompt, enumerate tasks prefixed with an invocation phrase:

```markdown
Execute the following tasks using subagents:
1. Search the codebase for all authentication-related files and summarise what already exists.
2. Find existing error-handling patterns to ensure the new code is consistent.
3. Look up the latest OAuth2 best practices.

Run each in parallel and report the combined findings before proceeding.
```

The main agent spins up anonymous subagents — each with its own isolated context
window — and aggregates their results. No `.agent.md` files are needed.

> **CLI users:** omit `target:`, replace `vscode/askQuestions` with `ask_user`. For
> project deliverables (source files, tests, docs), read and write with `edit`/`read` —
> `/fleet` sub-agents share the same filesystem. **Do not write session coordination state
> (task briefs, plan files, workflow notes) to the filesystem** — every parallel `/fleet`
> run in the same repo would collide on the same paths. Pass coordination context via
> dispatch prompts instead (see `copilot-fleet/references/coordination.md`).
> `store_memory` is a separate optional tool for persistent cross-session codebase facts
> (requires GitHub + Copilot Memory opt-in).
> Model pinning requires named agents in VS Code; CLI supports inline model assignment in NL.

Only `agent` (or `agent/runSubagent` for explicit context isolation) needs to be in
the `tools` list:

```yaml
tools: ['search', 'read', 'vscode/memory', 'agent']
```

### VS Code — invoke a named custom agent

When a subagent needs specific tools, a model, or reusable instructions, reference it
by name from its `.agent.md` file. Named squad agents carry a mandatory squad prefix
(created by the `copilot-squad` skill):

```markdown
Use the `<SquadName>-Planner` agent as a subagent to research the codebase and produce a
step-by-step implementation plan. Save it to /memories/session/plan.md.
```

The named subagent runs with its own model, tools, and body instructions — see
Pattern 9 to pin a cost-effective model for it. Add `agents` to restrict the allowlist:

```yaml
tools: ['search', 'read', 'vscode/memory', 'agent']
agents: ['<SquadName>-Planner', '<SquadName>-Implementer', '<SquadName>-CodeReviewer']
# All squad agent names carry a squad-name prefix — see the copilot-squad skill.
```

### Copilot CLI — ad-hoc subagents with per-subagent model assignment

The CLI `task` tool supports the same natural language style. Crucially, you can
assign a specific model to each subagent inline — no custom agent files needed:

```markdown
Perform an adversarial code review using two subagents in parallel:
- One subagent using Claude Sonnet — focus on security vulnerabilities and edge cases.
- One subagent using Gemini — focus on architecture and design inconsistencies.

Synthesise both results into a single prioritised findings report.
```

```markdown
Execute the following using subagents:
1. Use gpt-4o-mini to scan for all unused exports across the codebase.
2. Use claude-haiku to identify all TODO comments and categorise them by severity.
3. Use gemini-flash to summarise the test coverage gaps.
```

> **CLI note:** named custom agents are experimental and require
> `github.copilot.chat.cli.customAgents.enabled`. Only workspace-level agents
> (`.github/agents/`) are available to CLI sessions. Ad-hoc subagents work without
> this setting.

### Cloud agents

Cloud agents (GitHub Copilot coding agent) run remotely and do **not** support
subagent delegation of any kind — ad-hoc or named. A cloud agent session uses one
custom agent (selected at session start). Use the VS Code → CLI → Cloud handoff
chain instead of subagent nesting for cloud-based workflows.

### VS Code implementation note: NL delegation and `agent/runSubagent`

"Invoke a sub-agent" in an agent body uses natural language — the VS Code runtime
dispatches it via the `agent/runSubagent` tool under the hood. When the `copilot-squad`
skill's design rules say "delegate via `agent/runSubagent`", they refer to this same
mechanism. Both styles require `agent` in the `tools` frontmatter list; the natural-
language style is more concise while the explicit tool name is more precise.

---

## Pattern 6: Read-Only Agents

For reviewers, auditors, and planners that should never accidentally modify files:

```yaml
---
name: SecurityAuditor
description: Reviews all files for OWASP Top 10 vulnerabilities. Never edits files.
tools: ['search', 'read']
---
```

The absence of `edit` and `execute` from the `tools` list makes it impossible for
this agent to create, modify, or delete files, or run commands — even if the body
instructions suggest it.

---

## Pattern 7: Parallel Multi-Perspective Review

Run each review lens as a **parallel** subagent so findings stay independent and unbiased.
The coordinator shapes each subagent's focus through its prompt — no extra agent files
needed for a lightweight version.

```yaml
---
name: Thorough Reviewer
description: Reviews code from multiple angles in parallel and synthesizes findings.
tools: ['agent', 'read', 'search']
---
Review the changed files through multiple perspectives simultaneously.
Run these subagents **in parallel** (invoke all in the same turn):
- Correctness: logic errors, edge cases, type issues.
- Code quality: readability, naming, duplication.
- Security: OWASP Top 10 — injection risks, input validation, data exposure.
- Architecture: codebase patterns, design consistency, structural alignment.

After all subagents complete, synthesize findings into a prioritised summary.
Mark issues Critical / Major / Minor. Acknowledge what the code does well.
```

**Why parallel works here:** Each subagent approaches the code fresh, without being
anchored by what other perspectives found. Independence improves coverage.

**Scaling up:** When each perspective needs distinct tools, a dedicated model, or
reusable instructions, promote the design to a named specialist squad using the
`copilot-squad` skill — for example, a security reviewer with a security-focused MCP
server, or a code-quality reviewer with linting CLI tools.

**What the user sees:** Each subagent run appears as a collapsible tool call in chat —
collapsed by default (shows agent name + current tool); expand to see the full transcript,
prompt, and returned result.

---

## Pattern 8: Claude Format (`.claude/agents/`)

If you want to share an agent with Claude Code users, place it in `.claude/agents/`
as a `.md` file. The frontmatter uses Claude-specific keys:

```yaml
---
name: TestEngineer
description: Writes unit and integration tests. Does not modify production code.
tools: Read, Grep, Glob, Bash, Edit
disallowedTools: WebSearch
---
```

VS Code may map some Claude tool names to their VS Code equivalents, but this behaviour
is not guaranteed for all tools. Test agent behaviour in each environment if you need
cross-environment compatibility. The VS Code `.agent.md` format (with YAML arrays)
is strongly preferred when you only need VS Code support.

---

## Pattern 9: Per-Subagent Model Assignment

Assign a specific model to a subagent to optimise cost and speed. Use a cheaper,
faster model for high-volume steps (like search or implementation) and reserve the
strongest model for coordination and review steps.

### Copilot CLI — inline in natural language

Specify the model directly in the natural-language task description. No agent files
needed:

```markdown
Use gpt-4o-mini to run a subagent that scans the codebase for unused exports.

Use claude-haiku to implement the changes described in /memories/session/plan.md.
```

For adversarial or parallel tasks:

```markdown
Perform an adversarial code review using two subagents in parallel:
- One subagent using Gemini — focus on architecture and design inconsistencies.
- One subagent using Claude Sonnet — focus on security vulnerabilities and edge cases.

Synthesise both results into a single prioritised findings report.
```

### VS Code — `model` in frontmatter (for named agents)

When a named subagent already exists (created via the `copilot-squad` skill), pin its
model in that agent's frontmatter. It activates when the agent runs as a subagent,
overriding the main session model:

```yaml
---
name: Implementer
user-invocable: false
model: ['Claude Haiku 4.5 (copilot)', 'Gemini 3 Flash (Preview) (copilot)']
tools: ['search', 'read', 'edit', 'execute/runInTerminal', 'vscode/memory']
---
```

Use an **array** for a fallback chain — the system tries each model in order until
one is available.

### VS Code — model on a handoff

A handoff can also target a specific model for the next step when handing off to a
named agent:

```yaml
handoffs:
  - label: Start Implementation
    agent: Implementer
    prompt: Implement the plan from /memories/session/plan.md.
    send: true
    model: Claude Haiku 4.5 (copilot)
```

### Typical model tiers

For the canonical role-to-model mapping (with specific model IDs and rationale), see
`../../copilot-model-selection/references/squad-roles.md`.

Key principles:
- **Coordinator / main agent** — use a strong instruction-following model (Claude Sonnet family); it routes, clarifies, and synthesises
- **Explore sub-agents** — use a 0x free model (GPT-5 mini, GPT-4.1, GPT-4o); read-only search costs nothing
- **Implementation sub-agents** — use a code-tuned model (GPT Codex family or claude-haiku)
- **Review sub-agents** — use a strong analytical model; needs to detect subtle issues

---

## Pattern 10: Multi-Step Protocol Delegation

When an agent body has 3+ distinct protocol steps with different focuses, delegate each step
to a separate sub-agent invocation rather than executing everything in one context. This prevents
context window bloat, reduces interference between steps, and allows independent steps to run
in parallel.

### When to apply

Use sub-agent delegation for protocol steps when **all** of these are true:
- The agent has 3 or more protocol steps
- Each step has a clearly different focus (e.g., explore → implement → verify)
- Steps do not need the full accumulated context of earlier steps

### How to write the protocol

Instead of inline step instructions, tell the orchestrating agent to invoke a sub-agent per step:

````markdown
## Protocol

Execute each step in a separate sub-agent to keep contexts lean.

### Step 1 — Explore
Invoke a sub-agent: "Search the codebase for all authentication-related files.
Write a summary of existing patterns to /memories/session/explore.md."
Output: `/memories/session/explore.md`

### Step 2 — Plan
Read `/memories/session/explore.md`, then invoke a sub-agent:
"Using the exploration summary, write a step-by-step implementation plan.
Write it to /memories/session/plan.md."
Output: `/memories/session/plan.md`

### Step 3 — Implement (run after Step 2)
Read `/memories/session/plan.md`, then invoke a sub-agent:
"Read /memories/session/plan.md. Implement every step exactly as specified.
Run the build after all changes. Write notes to /memories/session/impl-output.md."
Output: `/memories/session/impl-output.md`

### Step 4a — Test (parallel with Step 4b)
Invoke a sub-agent **in the same turn as Step 4b**:
"Run the test suite and report failures to /memories/session/test-results.md."

### Step 4b — Security Review (parallel with Step 4a)
Invoke a sub-agent **in the same turn as Step 4a**:
"Review all changed files for OWASP Top 10 vulnerabilities.
Write findings to /memories/session/security-review.md."
````

### Visualizing parallelism

When two steps don't depend on each other, invoke their sub-agents in the same turn:

```
① Step 1  →  ② Step 2  →  ③ Step 3  →  ④a Step 4a ┐  same turn
                                          ④b Step 4b ┘
                                          ⑤ Step 5 (waits for 4a + 4b)
```

### Frontmatter requirements

```yaml
tools: ['search', 'read', 'vscode/memory', 'agent']
# No 'agents' allowlist needed for ad-hoc natural-language subagents.
# Add 'agents' only if invoking existing named agents from a copilot-squad setup.
```

### Memory handoff

Each sub-agent passes context to the next through files. The parent reads the previous
step's output file before invoking the next sub-agent.

- **VS Code:** use `vscode/memory` — local file store at `/memories/`; always available;
  no GitHub or opt-in requirement; files never expire.
- **CLI / fleet:** the `/fleet` orchestrator passes context between agents via dispatch
  prompts — no coordination files needed. Use the filesystem only for **project
  deliverables** (source files, docs, migrations). Optionally add `store_memory` for
  **persistent cross-session codebase facts** (requires GitHub + Copilot Memory opt-in;
  separate from workflow state). See `copilot-fleet/references/coordination.md`.
