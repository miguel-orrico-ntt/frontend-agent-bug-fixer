---
name: copilot-squad
description: >
  Use this skill when a user wants to create or expand a set of AI agents for their project
  — any time the request involves two or more agents, a "team" or "squad" of agents, or
  agents with distinct roles (like backend, frontend, reviewer, tester) that coordinate on
  shared work. Triggers for: "I want agents for my project", "set up a squad of agents",
  "create agents that work together", "add a new specialist agent to my team", or any
  request where multiple agent roles are implied even if the word "team" isn't used. The key
  signal is plurality — more than one agent, or adding to an existing multi-agent setup.
  Produces ready-to-use `.agent.md` files. Does NOT trigger for: configuring or fixing a
  single existing agent, editing AGENTS.md, setting up MCP servers, or Copilot settings
  questions.
---

# Squad Creator Skill

> **CLI users:** for parallel agent execution via the Copilot CLI `/fleet` command, use the
> **`copilot-fleet`** skill instead — it covers CLI-specific coordination, `store_memory`
> handoffs, `infer: false` visibility, and description-first dispatch design.

This skill scaffolds complete multi-agent squads — sets of cooperating `.agent.md` files
where every role is clearly defined and agents share context through `vscode/memory`.

> **Golden Rule (from `copilot-custom-agent`):** Before adding any line to an agent body,
> ask: "Could an agent figure this out by reading the code or config files?" If yes — skip
> it. Agent bodies are for non-obvious things only. Do not duplicate content already in
> `AGENTS.md`. Defer instead: `"Read <scope>/AGENTS.md for the project rules."`

**Always read the copilot-custom-agent SKILL.md before writing any `.agent.md` file** —
it governs valid frontmatter, tool names, and file locations.

| Reference file | When to read |
|---|---|
| `references/agent-templates.md` | Copy-paste starting templates for every role |
| `references/memory-conventions.md` | Memory layout, status-log format, and all output formats |
| `copilot-model-selection` skill | Model IDs, squad-role assignments, fallback chains, and cost tips — **always read before setting `model:`** |
| `copilot-custom-agent/references/frontmatter.md` | All frontmatter properties and constraints |
| `copilot-custom-agent/references/tools.md` | Valid tool names |
| `copilot-custom-agent/references/patterns.md` | Single-agent NL delegation, memory handoffs, parallel review, multi-step protocol delegation — NL sub-agent patterns that squad specialists also rely on |

---

## What a Squad Is

A squad is a set of `.agent.md` files that cooperate through shared session memory:

- **Orchestrator** — Sole user-facing entry point. Writes the task brief, drives the
  workflow sequence, and reports progress. Never writes code or makes implementation
  decisions.
- **Planner** — Always serial. Runs before any specialist. Researches the codebase and
  writes a concrete plan to memory. Never writes production code.
- **Specialists** — Do the actual work (implement, test, design, …). Each reads the plan
  from memory and appends a status update when done.
- **Reviewer** — Always serial. Runs last. Invokes two sub-agents that receive the
  **identical task and context** — differing only in model family — to independently
  review all squad output, then merges their findings into one report. Read-only — never
  edits files. Triggers a targeted fix loop on Critical or Major findings.

---

## Workflow

### Step 1 — Capture Intent

Understand what the squad must accomplish. If missing:

1. **Project / domain?** (language, framework, existing structure?)
2. **Task type?** (feature, migration, review, documentation, …)
3. **Specialists needed?** (user may name them, or derive from the project — see Step 2)
4. **Output location?** (default: `.github/agents/`)

Use `vscode/askQuestions` in one round. Don't ask what you can discover by inspecting the
project yourself.

### Step 2 — Analyse the Project (when specialists are unknown)

Explore the project to infer the minimal specialist set:

- Read `AGENTS.md` / `README.md` / `docs/` for architecture overview
- List source directories to identify major concerns
- Check `.github/agents/` for existing agents — to avoid duplication **and** to detect
  whether a squad for this domain already exists (if so, extend it rather than create a new one)

Prefer 4–6 agents. More than 8 becomes unwieldy.

**Common specialist patterns by project type:**

| Project type | Likely specialists |
|---|---|
| Web app (full-stack) | BackendDeveloper, FrontendDeveloper, TestEngineer |
| API service | ApiDeveloper, DatabaseEngineer, TestEngineer |
| CLI / tooling | Developer, TestEngineer, DocumentationWriter |
| Data pipeline | DataEngineer, QualityChecker, DocumentationWriter |
| Infrastructure | InfraEngineer, SecurityReviewer, DocumentationWriter |
| Multi-service | ServiceDeveloper, IntegrationEngineer, TestEngineer |

### Step 3 — Design the Squad

Present the squad design to the user and get **explicit confirmation before writing any
files**:

```
## Squad: <SquadName>

### Agents
1. **<SquadName>-Orchestrator** — User-facing entry point. Coordinates the full workflow.
2. **<SquadName>-Planner** — Researches the codebase and writes the implementation plan.
3. **<SquadName>-<SpecialistA>** — <one sentence: role and when it runs>
4. **<SquadName>-<SpecialistB>** — …
5. **<SquadName>-Reviewer** — Mandatory final step; dual sub-agents receive the identical
   task, differ only in model family, review all output in parallel, and findings are
   merged into one report.

### Execution Sequence
① <SquadName>-Planner                              (serial — always first)
② <SquadName>-<SpecialistA>  ┐  invoke together   (parallel — independent outputs)
② <SquadName>-<SpecialistB>  ┘
③ <SquadName>-<SpecialistC>                        (serial — depends on ② output)
④ <SquadName>-Reviewer                             (serial — always last; sub-agents run
                                                    in parallel internally)
── if Critical or Major findings ───────────────────────────────────────────────────
Fix › only the specialist(s) that own the affected files
④ Re-review                                        (repeat until ✅ or ⚠️)

### Memory Layout
See references/memory-conventions.md for file layout and all output formats.
```

### Step 4 — Create the Agent Files

Read `references/agent-templates.md` for copy-paste starting templates for every role.
Read the `copilot-model-selection` skill before setting any `model:`.

Create in this order: **Orchestrator → Planner → Specialists (alphabetical) → Reviewer
parent → ReviewerA → ReviewerB**.

**Agent naming — squad prefix is mandatory:**

Every file name and every entry in any `agents:` list must carry the squad name as a
prefix. This prevents collisions when multiple squads share `.github/agents/`:

```
<SquadName>-Orchestrator.agent.md    agents: ['<SquadName>-Planner', ...]
<SquadName>-Planner.agent.md
<SquadName>-Developer.agent.md
<SquadName>-Reviewer.agent.md        agents: ['<SquadName>-ReviewerA', '<SquadName>-ReviewerB']
<SquadName>-ReviewerA.agent.md
<SquadName>-ReviewerB.agent.md
```

**Coexisting with a CLI fleet for the same project domain:**  
`target: vscode` on all squad agents (see below) isolates them at runtime — the CLI will
not pick them up. However, two files still cannot share the same filename in
`.github/agents/`. Because CLI fleet agents are general-purpose and portable, the naming
distinction belongs on the VS Code squad agents (the constrained side). A common pattern
is to add a `-VS` suffix to VS Code squad agent filenames, or simply use different squad
name prefixes for each runtime:

```
# Option A — suffix on VS Code squad agents
<SquadName>-Planner-VS.agent.md       ← VS Code squad   (target: vscode)
<SquadName>-Planner.agent.md          ← CLI fleet / general use

# Option B — different squad-name prefix per runtime
<SquadName>-Planner.agent.md          ← VS Code squad   (target: vscode)
<SquadName>CLI-Planner.agent.md       ← CLI fleet / general use
```

Memory session paths do **not** require the squad prefix unless multiple squads run in
the same session. For multi-squad projects, prefix memory paths too (e.g.,
`/memories/session/<squad>-plan.md`).

**Every agent must:**

- Include `vscode/memory` in `tools`
- Include `todo` in `tools` (frontmatter alias) and use `#todos` in the body to show progress through the agent's steps
- Set `target: vscode` — scopes the agent to VS Code and prevents the Copilot CLI from
  picking it up (CLI agents use `store_memory` and `infer:`, which are incompatible with
  VS Code squad frontmatter; also, `vscode/memory` does not exist in the CLI runtime)
- Embed the status protocol in its body — format defined in `references/memory-conventions.md`
- Be placed in `.github/agents/` with the squad-prefixed filename

### Step 5 — Validate

Before handing back to the user:

- [ ] Squad design confirmed by the user before files were created
- [ ] All `.agent.md` files exist in `.github/agents/`
- [ ] Every agent named in any `agents:` list has a matching `.agent.md` file
- [ ] All agent names carry the squad prefix (`<Squad>-Planner`, not `Planner`)
- [ ] All tool names in `tools` are valid (check `copilot-custom-agent/references/tools.md`)
- [ ] Memory file paths are identical across all agents that share the same file
- [ ] Status protocol embedded in every agent body
- [ ] `todo` in every agent's `tools` frontmatter and `#todos` used in the body to surface progress
- [ ] `infer` is not used in any VS Code squad agent — `infer` is a CLI-only field used by `copilot-fleet` agents; VS Code squad agents use `user-invocable` / `disable-model-invocation` instead
- [ ] All agents have `target: vscode` — prevents CLI from picking up VS Code-only agents
- [ ] If a CLI fleet for the same domain also exists, filenames do not collide — VS Code squad agents carry the distinguishing suffix/prefix (e.g., `-VS`) since fleet agents are general-purpose
- [ ] **Orchestrator:** `user-invocable: true`; `tools` does not include `edit` or `execute`
- [ ] **Orchestrator body contains the verbatim-spec rule** as both a `> [!IMPORTANT]` callout after the intro paragraph AND a bolded `VERBATIM RULE:` label inside the task-brief writing step (see **Orchestrator Design Rules** section below for the exact wording)
- [ ] **Planner:** `user-invocable: false`, `disable-model-invocation: true`, no `edit` in
     tools, has `agent` in tools; and `agents: ['Explore']` if an `Explore` agent exists in `.github/agents/` (check before adding)
- [ ] **All specialists:** `user-invocable: false`, `disable-model-invocation: true`
- [ ] **Specialists with 3+ protocol steps:** `agent` in tools, each step delegates to a
     sub-agent using natural language (same mechanism as `agent/runSubagent` — see Pattern 5 note in `copilot-custom-agent/references/patterns.md`)
- [ ] **Reviewer + both sub-agents:** `user-invocable: false`, `disable-model-invocation: true`,
     no `edit` or `execute` in tools
- [ ] ReviewerA and ReviewerB receive the **identical** task and context — differentiated only by model family (no role or scope splits)
- [ ] Sub-agents write to `review-a.md` / `review-b.md`; only Reviewer parent writes `review.md`
- [ ] Orchestrator fix loop re-invokes only the specialists that own the affected files

---

## Orchestrator Design Rules

> [!IMPORTANT]
> **Rule 1 is non-negotiable and must be visibly enforced in every generated Orchestrator
> body.** Add a `> [!IMPORTANT]` callout block immediately after the intro paragraph of
> every Orchestrator `.agent.md` file that quotes this rule verbatim. Also restate it as
> a bolded `VERBATIM RULE:` label inside the task-brief writing step. An Orchestrator
> that omits this rule is incomplete regardless of all other content.

1. **Pass the user-supplied specification verbatim.** When writing `task-brief.md` and
   when forwarding it to any agent, copy the user's input **exactly as written** — word
   for word, including all field names, acceptance criteria, business rules, and edge
   cases. Do **not** summarise, paraphrase, condense, or re-interpret any part of it.
   The task brief is the single source of truth for both the Planner and the Reviewer —
   anything lost here is lost forever downstream.
   **Implementation requirement:** The generated Orchestrator body must contain **both**:
   - a `> [!IMPORTANT]` callout block after the intro paragraph quoting this rule, and
   - a bolded `VERBATIM RULE:` label inside the task-brief writing step.
2. **Sole entry point.** `user-invocable: true`. Every other agent is hidden.
3. **No implementation tools.** `tools` must not include `edit` or `execute` — only
   `search`, `read`, `agent`, `vscode/memory`, and `vscode/askQuestions`.
4. **Write the task brief before invoking any agent.** Format: `references/memory-conventions.md`.
5. **Report each phase to the user** before invoking the next agent (`⏳ Planning…`,
   `⏳ Implementing…`).
6. **Invoke independent specialists in the same turn.** When agents read the same plan and
   write to different output files they are fully independent — invoke them together.
   Annotate with `┐ … ┘` in the body.
7. **Fix loop targets only affected specialists.** `review.md` lists the owner agent for
   each finding. Re-invoke only those agents — not the full squad. Repeat review after
   each fix cycle until the report is ✅ or ⚠️.

---

## Planner Design Rules

1. **Read task-brief.md before planning.** Surface ambiguities with `vscode/askQuestions`
   before writing a single line of the plan.
2. **Delegate deep codebase searches to Explore.** Use natural language to invoke the
   predefined `Explore` agent for large-scale file reads — preserves the Planner's context
   window for synthesis. `Explore` is a predefined agent with its own model; invoke it by
   name if it exists in `.github/agents/`. Requires `agent` in tools and `agents: ['Explore']`
   (add `agents:` only when `Explore` is present — check `.github/agents/` before including it).
3. **Write a plan specific enough that specialists need not make architectural decisions.**
   Reference concrete existing files as patterns; never invent novel approaches.
4. **Never write production code.** `tools` must not include `edit`.
5. **Surface blockers explicitly.** If prerequisites are missing or decisions are unresolved,
   write them in `plan.md` and stop — do not proceed with assumptions.

---

## Specialist Design Rules

1. **Read plan.md before touching any file.** Implement exactly what the plan says — no
   unasked features, no unrequested refactoring.
2. **One concern per agent.** A test engineer should not fix bugs; a developer should not
   write tests.
3. **Check for existing helpers first.** Before writing new utility logic, search the
   codebase for an equivalent. Extract shared logic into helpers; coordinate through memory
   if multiple specialists need the same one.
4. **Decompose 3+ protocol steps into sub-agents.** If the specialist has three or more
   distinct phases (e.g., explore → implement → verify), delegate each phase to a sub-agent
   using natural language. Add `agent` to tools — no `agents:` allowlist is needed for
   ad-hoc sub-agents. Independent phases run in the same turn.
5. **Verify after every change.** Run build, tests, or lint and report results in the output
   file before writing to memory.
6. **Stop on auth failure.** If an external service call returns an auth error, stop and
   report to the Orchestrator — do not retry silently.

---

## Reviewer Design Rules

1. **Always last.** Invoked only after all specialists have written their outputs to memory.
   Never runs in parallel with any specialist.
2. **Never edit files.** `tools` must not include `edit` or `execute`. Strictly read-only.
3. **Two adversarial sub-agents, same task, different model families.** Both sub-agents
   receive the **identical review task and context** — the only difference is the model.
   Do not assign different roles, scopes, or focus areas to each sub-agent. Each
   sub-agent's mandate: *assume the implementation is wrong until proven otherwise*.
   Actively probe for failure modes — edge cases, race conditions, missing auth checks,
   injection vectors, OWASP Top 10. Never award PASS unless every concern has been
   explicitly eliminated. Running the same task against different model families surfaces
   complementary classes of issues that a single model would miss. See the
   `copilot-model-selection` skill for recommended models.

   > **Why named agent files instead of NL sub-agents?** VS Code cannot specify a model
   > inline for anonymous ad-hoc sub-agents — the only way to guarantee different model
   > families is to create `ReviewerA.agent.md` and `ReviewerB.agent.md` with `model:`
   > pinned in their frontmatter. CLI fleet squads use the built-in `rubber-duck` agent
   > instead, which provides cross-family review automatically without extra files.
   > See the `copilot-fleet` skill.
4. **Merge with escalation — never suppress.** After both sub-agents complete, deduplicate
   their findings, tag each with its source (🔁 both / 🅰 ReviewerA only / 🅱 ReviewerB only),
   and use the **higher** severity when they disagree. Never downgrade during merge.
5. **Sub-agents write to staging files only.** `review-a.md` and `review-b.md` are private
   staging files written by the sub-agents. Only the Reviewer parent writes `review.md`.
6. **Tag every finding with an owner agent.** The owner is the specialist that created the
   affected file. The Orchestrator reads `review.md` to decide which agents to re-invoke in
   the fix loop.

---

## Updating an Existing Squad

1. Read all existing agent files before changing anything.
2. Add new specialists **without touching agents that already work**.
3. Update the Orchestrator: add the new agent to `agents:`, update the workflow sequence.
4. Keep memory paths consistent with the existing squad's conventions.
