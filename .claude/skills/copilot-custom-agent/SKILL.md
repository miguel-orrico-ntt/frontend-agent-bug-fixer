---
name: copilot-custom-agent
description: >
  Use this skill when working with a SINGLE GitHub Copilot custom agent file (.agent.md) in VS Code
  or the Copilot CLI. Use for: creating a new agent persona with a specific role; restricting an agent
  to only certain tools (e.g., making an agent read-only or limiting what it can edit); pinning a
  model to an agent; writing or refining agent body instructions; configuring handoffs; delegating
  steps to ad-hoc subagents via natural language (no extra .agent.md files needed); adding tool sets
  or MCP tools to an agent's configuration; targeting an agent to VS Code, Copilot CLI, or both;
  troubleshooting agents that aren't showing up in the @agents picker or aren't being invoked.
  NOT for: designing a full multi-agent squad — creating TWO OR MORE named agents (use copilot-squad
  for VS Code squads, copilot-fleet for CLI fleets); setting up or configuring an MCP server itself;
  AGENTS.md or .instructions.md files (use agents-md); agents running in GitHub Copilot coding agent
  workflows outside VS Code.
---

# Agent Customization Skill

Creates and updates `.agent.md` custom agent files — specialized AI personas with their own
instructions, tools, and workflows — for VS Code and the Copilot CLI.

## Reference Files

Read these as needed — do not duplicate their content in agent bodies or SKILL.md:

| File | When to read it |
|---|---|
| `references/frontmatter.md` | All YAML frontmatter properties, constraints, minimal copy-paste templates |
| `references/tools.md` | Built-in tool names, aliases, and quick-reference table by agent type |
| `references/patterns.md` | Single-agent NL delegation, memory handoff, parallel review, multi-step protocols |
| `copilot-model-selection` skill | Model IDs, multipliers, fallback chains — **always read before setting `model:`** |

---

## The Golden Rule: Only Include Non-Obvious Things

Before adding any line to an agent body, ask:
**"Could an agent figure this out by reading the code or config files?"**

If yes — skip it. Agents can read directory structures, existing `.agent.md` files, `AGENTS.md`
context files, and existing code. Agent bodies are for things that *aren't* visible there:

- The agent's specific role and boundaries within the squad
- Non-obvious protocol steps the agent must follow every time
- Output contracts (what to write to memory, in what format)
- Tool restrictions that differ from the default

**Do not duplicate content already in `AGENTS.md`.** If a rule belongs in `AGENTS.md` (code
rules, patterns, common mistakes), put it there — not in the agent body. Agent bodies that
re-state `AGENTS.md` create stale divergence when rules change. Defer instead:

> "Read `<scope>/AGENTS.md` for the project rules that apply to this scope."

**Redundant content actively degrades quality** — it wastes the agent's context window and
dilutes real signal with noise it already has.

---

## Scope of This Skill: One Agent

This skill creates or updates **exactly one** `.agent.md` file. Both `copilot-squad` and
`copilot-fleet` use this skill implicitly — every individual agent they produce is governed
by the frontmatter rules, tool names, and validation criteria defined here.

| What you need | Which skill |
|---|---|
| One agent file, any purpose | **This skill** (`copilot-custom-agent`) |
| Multi-step work inside one agent, no extra files | **This skill** — use NL subagent delegation |
| Two or more named VS Code agents coordinating together | `copilot-squad` (uses this skill internally) |
| CLI fleet of parallel agents via `/fleet` | `copilot-fleet` (uses this skill internally) |

---

## When to Create a Custom Agent

Custom agents are the right choice when you need a **persistent persona** with:
- Specific tool restrictions (read-only mode, no terminal access)
- A preferred AI model
- Repeated specialized instructions you'd otherwise paste every time
- Handoffs to guide users from one step to the next
- Ad-hoc subagent delegation for multi-step protocols (no extra agent files needed)

For one-off tasks that don't need tool restrictions, use prompt files instead. For
portable reusable capabilities with scripts, use skills.

---

## Natural-Language Subagent Delegation

Both VS Code and the Copilot CLI let an agent delegate steps to anonymous subagents
purely through natural language in the agent body — **no extra `.agent.md` files
are needed**. This is the preferred way to build multi-step protocols inside a
single agent.

### VS Code and CLI — ad-hoc subagents

In the agent body, enumerate tasks prefixed with an invocation phrase:

```markdown
Execute the following tasks using subagents:
1. Search the codebase for all authentication-related files and summarise what already exists.
2. Find existing error-handling patterns to ensure the new code is consistent.
3. Identify any TODO comments related to this feature and report them.

Run tasks 1 and 2 in parallel. Wait for both before starting task 3.
```

Add `agent` to the `tools` list (no `agents` allowlist required for ad-hoc subagents):

```yaml
tools: ['search', 'read', 'vscode/memory', 'agent']
```

### CLI — per-subagent model assignment

In CLI agents, specify the model for each subagent inline in the natural language
description — no additional agent files needed:

```markdown
Perform an adversarial code review using two subagents in parallel:
- One subagent using Gemini — focus on architecture and design inconsistencies.
- One subagent using Claude Sonnet — focus on security vulnerabilities and edge cases.

Synthesise both results into a single prioritised findings report.
```

Or for heterogeneous tasks:

```markdown
Execute the following using subagents:
1. Use gpt-4o-mini to scan for all unused exports across the codebase.
2. Use claude-haiku to identify all TODO comments and categorise them by severity.
3. Use gemini-flash to summarise the test coverage gaps.
```

> **Note:** Per-subagent model assignment in the CLI requires the `task` tool to be
> available. Named custom agents in CLI are experimental
> (`github.copilot.chat.cli.customAgents.enabled`). Ad-hoc subagents work without
> this setting.

### VS Code — invoke a named agent as a subagent

When a subagent needs specific tools, a model, or reusable instructions, reference an
existing named agent by its file name:

```markdown
Use the `SecurityAuditor` agent as a subagent to review all changed files for
OWASP Top 10 vulnerabilities. Write findings to /memories/session/security.md.
```

Add the agent name to the `agents` allowlist:

```yaml
tools: ['search', 'read', 'vscode/memory', 'agent']
agents: ['SecurityAuditor']
```

For more worked examples (parallel review, orchestrator–specialist, multi-step
protocols, memory handoff), see `references/patterns.md`.

---

## File Locations

Both VS Code and the Copilot CLI read from the same directories. The CLI also checks
`.claude/agents/` as an alternative. Both environments detect plain `.md` and `.agent.md` extensions.

| Scope | Location | Available in |
|---|---|---|
| Workspace (shared with team) | `.github/agents/<name>.agent.md` | VS Code + CLI |
| Workspace (Claude format) | `.claude/agents/<name>.md` | CLI only |
| User profile (personal, all workspaces) | `~/.copilot/agents/<name>.agent.md` | VS Code + CLI |
| User profile (Claude format) | `~/.claude/agents/<name>.agent.md` | CLI only |
| Org / Enterprise | `/agents/` in `.github-private` repo | GitHub.com + CLI |

**Conflict resolution:** lowest-level config wins — repo overrides user in both environments.

---

## File Structure

```
---
<YAML frontmatter>
---

<Markdown body — agent instructions>
```

The body is prepended to every user prompt when the agent is active. Keep it focused and
purposeful — include only what genuinely changes the agent's behavior.

---

## Workflow: Creating a New Agent

### 1. Interview the user

Ask only what you need:
- What role / persona should this agent play?
- Which tools does it need? (default: all — be explicit only when restricting)
- Should it be user-selectable, or only invoked as a subagent?
- Does it start other agents? If so, which ones? *(If the answer implies two or more distinct named agent files, redirect to `copilot-squad` (VS Code) or `copilot-fleet` (CLI) — this skill creates one file only.)*
- Should it hand off to another agent when done?
- **Target: VS Code only, Copilot CLI only, or both?** (governs which frontmatter fields apply)
- **Where should the agent be saved?** If the user hasn't specified, ask. Copilot looks for agents in these default folders (users can edit these settings):
  - **Workspace-level** (shared with the team, scoped to this project): `.github/agents/`, `.claude/agents/`
  - **User-level** (personal, available across all workspaces): `~/.copilot/agents/` (VS Code + CLI), `~/.claude/agents/` (CLI only)
  
  Workspace agents are the right fit for project-specific roles (e.g., a reviewer who knows this codebase's conventions). User-level agents are better for personal workflows you want everywhere. Default to asking if there's any ambiguity.

### 2. Choose a name

The file name (without `.agent.md`) is the default agent name.
- PascalCase for agents other agents invoke by name (`BackendDeveloper`)
- kebab-case for user-facing agents (`security-reviewer`)

### 3. Write the frontmatter

The only required field is `description`. Write it as a plain YAML string — **do not use
`>` or `|` block scalars**; they can break rendering in some contexts. Indent continuation
lines by 2 spaces. Start minimal — add optional fields only when they add real value:

```yaml
---
description: One sentence describing what this agent does and when to use it.
  Additional detail on a continuation line if needed.
---
```

Common optional fields to consider:

| Field | Environment | When to add |
|---|---|---|
| `tools` | Both | Restrict from the default (all tools). See `references/tools.md` for valid names. |
| `model` | Both | Pin to a specific model. **Read the `copilot-model-selection` skill first.** |
| `target: vscode` | VS Code | Exclude from CLI and GitHub.com |
| `user-invocable: false` | VS Code | Subagent-only agents hidden from the picker |
| `disable-model-invocation: true` | VS Code | Prevent auto-delegation (overrideable by naming this agent in a coordinator's `agents` list) |
| `agents` | VS Code | Allowlist of permitted subagents (`['*']` = all, `[]` = none) |
| `handoffs` | VS Code | Suggested next steps shown as buttons after the response |
| `argument-hint` | VS Code | Short hint in the chat input field |
| `hooks` | VS Code | Scoped lifecycle hooks (requires `chat.useCustomAgentHooks`) |
| `infer: false` | CLI | Hides from user picker and prevents auto-delegation (CLI equivalent of `user-invocable: false` + `disable-model-invocation: true`) |
| `mcp-servers` | CLI / cloud | Bundle MCP servers (ignored in VS Code) |

For full syntax, constraints, and minimal copy-paste templates for every field, read
`references/frontmatter.md`.

### 4. Write the body

Structure the body to tell the agent:
1. **What it is** — one-line identity statement
2. **Its protocol** — numbered steps it follows every time
3. **What it must not do** — explicit constraints
4. **Output format** — if it writes to files or memory

Apply the Golden Rule to every line. Keep the body under 100 lines for lean agents; longer bodies
are fine for complex orchestrators.

**Multi-step work inside a single agent:** For agents with 3+ distinct protocol steps,
delegate each step to an ad-hoc sub-agent using natural language — see
[Natural-Language Subagent Delegation](#natural-language-subagent-delegation) above and
Pattern 10 in `references/patterns.md`. This keeps each sub-agent's context lean and
allows independent steps to run in parallel — **without creating extra `.agent.md` files**.

**Need multiple named specialist agents?** That is out of scope for this skill.
Use `copilot-squad` (VS Code) or `copilot-fleet` (CLI) instead.

### 5. Validate

Before saving:
- [ ] `description` is present, accurate, written as a plain YAML string (no `>` or `|` block scalars), and does not exceed 1024 characters
- [ ] All tool names in `tools` exist in `references/tools.md`
- [ ] All names in `agents` match real `.agent.md` files (VS Code only)
- [ ] `model` is a valid model ID (check `copilot-model-selection/references/catalog.md`)
- [ ] YAML is valid — no tabs, strings containing `:` must be quoted
- [ ] VS Code-only fields (`argument-hint`, `handoffs`, `user-invocable`, `disable-model-invocation`, `hooks`) are not used in a CLI-only agent
- [ ] CLI-only field (`infer`) is not used in a VS Code-only agent
- [ ] Body doesn't claim tools excluded from the `tools` list (e.g., says "edit files" but `edit` is absent)
- [ ] If the agent has 3+ protocol steps: `todo` is in `tools` (VS Code only — CLI fleet todo tracking is handled by the main fleet agent, not sub-agents)
---

## Workflow: Updating an Existing Agent

1. Read the current file
2. Understand why the change is needed — what behavior is missing or wrong?
3. Make the minimal change that fixes the problem
4. Don't rewrite sections that aren't broken

---

## Security Considerations

- Grant agents only the tools they actually need (principle of least privilege)
- Read-only agents (`tools: ['search', 'read']`) cannot accidentally modify files
- Agents that run terminal commands (`execute`) should have a narrowly scoped body
- Avoid including secrets or credentials in agent body text
