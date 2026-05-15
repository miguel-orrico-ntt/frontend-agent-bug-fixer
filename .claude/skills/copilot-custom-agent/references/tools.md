# Built-in Tools Reference

Tools in `.agent.md` are specified in the `tools` list. The same **aliases** work in both
VS Code and the Copilot CLI. Individual sub-tool names differ per environment.

---

## Aliases — work in both VS Code and CLI

Use these in the `tools` list regardless of target environment. Omit `tools` entirely to
enable all tools; use `[]` to disable all.

| Alias | VS Code individual tools | Copilot CLI | Cloud agent (GitHub.com) | Description |
|---|---|---|---|---|
| `search` | `search/codebase`, `search/fileSearch`, `search/textSearch`, `search/listDirectory`, `search/usages`, `search/changes` | `grep`, `glob` | `Grep`, `Glob` | Find files and text |
| `read` | `read/readFile`, `read/problems`, `read/terminalLastCommand`, `read/terminalSelection`, `read/getNotebookSummary`, `read/readNotebookCellOutput` | `view` | `Read`, `NotebookRead`, `view` | Read files and state |
| `edit` | `edit/editFiles`, `edit/createFile`, `edit/createDirectory`, `edit/editNotebook` | `edit`, `create`, `apply_patch` | `Edit`, `MultiEdit`, `Write`, `NotebookEdit` | Create and modify files |
| `execute` | `execute/runInTerminal`, `execute/getTerminalOutput`, `execute/createAndRunTask`, `execute/runNotebookCell`, `execute/testFailure` | `bash`, `powershell` | `shell`, `Bash`, `powershell` | Run commands |
| `web` | `web/fetch` | `web_fetch` | `WebSearch`, `WebFetch` | Fetch URLs / web search |
| `agent` | `agent/runSubagent` | `task` | `custom-agent`, `Task` | Invoke a subagent |
| `todo` | *(use `#todos`)* | `update_todo` | `TodoWrite` | Manage task lists |
| `*` | all tools | all tools | all tools | Everything (default when omitted) |

> **VS Code only:** sub-tool paths like `search/codebase` or `execute/runInTerminal` can be
> used individually to enable only that one tool. This granularity does not exist in the CLI
> or cloud agent.

---

## VS Code-only tools

These are not available in CLI agents.

### `vscode/` special tools

| Tool name | Description |
|---|---|
| `vscode/askQuestions` | Interactive questions carousel — blocks until the user answers |
| `vscode/memory` | Persistent notes across sessions — used for agent-to-agent handoffs |
| `vscode/extensions` | Search for and ask about VS Code extensions |
| `vscode/installExtension` | Install a VS Code extension |
| `vscode/runCommand` | Run a VS Code command |
| `vscode/getProjectSetupInfo` | Get project scaffolding instructions |
| `vscode/VSCodeAPI` | Ask about VS Code extension development APIs |

### Standalone tools

| Tool name | Description |
|---|---|
| `#todos` | Structured todo list to track task progress |
| `#selection` | Get the current editor selection (active only when text is selected) |
| `#newWorkspace` | Create a new VS Code workspace |

### `browser` *(Experimental)*

Requires `workbench.browser.enableChatTools`. Use the `browser` set name or individual tools.

### Extension tools

```yaml
tools: ['azure.some-extension/some-tool']
```

---

## CLI-only named tools

Use these in `tools` for CLI agents where you need finer control than an alias provides.

| Tool name | Description |
|---|---|
| `ask_user` | Ask the user a clarifying question (≈ `vscode/askQuestions`) |
| `store_memory` | Persist facts across sessions (≈ `vscode/memory`) |
| `update_todo` | Update task checklist (≈ `#todos`) |
| `skill` | Invoke a custom skill |
| `report_intent` | Report what the agent plans to do next |
| `show_file` | Display a file prominently in the output |
| `fetch_copilot_cli_documentation` | Look up CLI documentation |
| `task_complete` | Signal task completion (autopilot mode only) |
| `exit_plan_mode` | Exit plan mode |
| `lsp` | Language server refactoring *(experimental)* |
| `sql` | Query session data *(experimental)* |

---

## MCP server tools

Same `<server-name>/<tool-name>` pattern in both environments:

```yaml
tools: ['my-mcp-server/*']            # all tools from a server
tools: ['github/create_pull_request']  # single tool (VS Code / cloud agent)
tools: ['github-mcp-server/*']         # single tool (CLI — note the different server name)
```

**Built-in servers by environment:**

| Environment | Built-in servers |
|---|---|
| VS Code / cloud agent | `github`, `playwright` |
| Copilot CLI | `github-mcp-server`, `playwright`, `fetch`, `time` |

---

## Quick reference

| Agent type | VS Code `tools` | CLI `tools` | Cloud agent `tools` |
|---|---|---|---|
| Read-only analyst | `['search', 'read']` | same | same |
| Planner | `['search', 'read', 'web', 'vscode/memory', 'vscode/askQuestions', 'agent']` | `['search', 'read', 'web', 'agent', 'store_memory', 'ask_user']` | `['search', 'read', 'web', 'agent']` |
| Implementer | `['search', 'read', 'edit', 'execute/runInTerminal', 'vscode/memory']` | `['search', 'read', 'edit', 'execute', 'store_memory']` | `['search', 'read', 'edit', 'execute']` |
| Orchestrator | `['search', 'read', 'vscode/memory', 'agent', 'vscode/askQuestions']` | `['search', 'read', 'agent', 'store_memory', 'ask_user']` | `['search', 'read', 'agent']` |
| Full-access | omit `tools` | omit `tools` | omit `tools` |
| No tools | `[]` | `[]` | `[]` |
