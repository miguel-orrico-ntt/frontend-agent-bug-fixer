# Tooling Ecosystem Analysis — Reference

This reference defines how to detect, classify, and assess the installed tooling ecosystem from session debug logs. The session analyzer SKILL.md references this file for the **Installed Tooling Ecosystem** report section.

## Tooling taxonomy

Every tool detected in a session belongs to one category. Assign by matching the tool name or MCP prefix against the patterns below.

| Category | Description | Detection patterns |
|----------|-------------|-------------------|
| **Token Optimizers** | Reduce context size, compress prompts, or cache aggressively to lower token spend | `rtk`, `caveman`, `prompt-compress`, `context-pruner` |
| **Code Intelligence / Indexers** | Build and query knowledge graphs, symbol indices, or semantic maps of the codebase | `gitnexus`, `graphify`, `sourcegraph`, `codesearch` |
| **Linters & Formatters** | Enforce code style, catch errors statically, or auto-format output | `eslint`, `prettier`, `dotnet_format`, `ruff`, `pylint`, `stylelint`, `biome` |
| **Test Runners** | Execute unit, integration, e2e, or accessibility tests | `playwright`, `vitest`, `jest`, `xunit`, `nunit`, `tunit`, `pytest`, `runTests`, `run_playwright_code` |
| **Design Tools** | Interact with design platforms (read/write frames, components, tokens) | `figma`, `use_figma`, `stitch`, `adobe_xd` |
| **Project Management** | Fetch or update tickets, stories, boards, wiki pages | `atlassian`, `jira`, `confluence`, `linear`, `shortcut`, `azure_boards` |
| **Infrastructure / Cloud** | Provision, deploy, or manage cloud resources | `azure_mcp`, `aspire`, `terraform`, `pulumi`, `bicep`, `aws`, `gcp`, `docker` |
| **Documentation** | Search or fetch official docs, generate docs | `microsoftdocs`, `microsoft_docs`, `microsoft_code_sample`, `devdocs` |
| **Language Servers** | Provide IDE-level intelligence (completions, diagnostics, refactoring) | `pylance`, `typescript`, `omnisharp`, `rust_analyzer`, `gopls` |
| **Code Quality / Dead Code** | Detect dead code, duplication, complexity, coverage gaps | `fallow`, `sonar`, `codeclimate`, `codecov` |
| **AI / ML Platforms** | Interact with AI model registries, evaluation, tracing | `foundry`, `mlstudio`, `aitk`, `langsmith`, `wandb` |
| **Version Control** | Git operations, PR management, issue tracking | `github`, `github-pull-request`, `git` |
| **Diagramming** | Generate visual diagrams (flowcharts, architecture, ERDs) | `mermaid`, `generate_diagram`, `d2`, `plantuml` |
| **Browser / UI Testing** | Automate browser interaction for visual QA | `open_browser_page`, `click_element`, `screenshot_page`, `navigate_page` |
| **Other** | Tools that don't fit the categories above | *(fallback)* |

## Detection logic

Tools appear in session logs through multiple signals. Check all of them:

### 1. Tool definitions (`tools_*.json`)

Each turn's `tools_*.json` file lists every tool available to the agent. Parse these to get the **full installed toolset**, including tools that were never called:

```python
import json, glob, os

def extract_installed_tools(session_dir):
    """Extract all tool names from tools_*.json files."""
    tools = {}
    for f in sorted(glob.glob(os.path.join(session_dir, 'tools_*.json'))):
        with open(f) as fh:
            data = json.load(fh)
        for tool in data:
            name = tool.get('function', {}).get('name', tool.get('name', ''))
            if name and name not in tools:
                tools[name] = {
                    'description': tool.get('function', {}).get('description', tool.get('description', ''))[:200],
                    'source_file': os.path.basename(f)
                }
    return tools
```

### 2. Tool calls (`tool_call` events in JSONL)

These are tools that were **actually invoked**. Cross-reference with the installed set to find unused tools.

### 3. MCP tool prefixes

MCP server tools follow the pattern `mcp_<server>_<tool>`. Group by server prefix:

```python
def group_mcp_tools(tool_names):
    """Group MCP tools by server."""
    servers = {}
    for name in tool_names:
        if name.startswith('mcp_'):
            parts = name.split('_', 2)
            server = parts[1] if len(parts) > 1 else 'unknown'
            servers.setdefault(server, []).append(name)
    return servers
```

### 4. System prompt references

`system_prompt_*.json` files may contain `<instruction forToolsWithPrefix="mcp_*">` blocks that describe MCP server purpose and usage rules. Extract these to enrich tool descriptions.

### 5. Hook-installed tools

Some hooks install or gate tools. Check `hook` events for tool-related hook scripts (e.g. `agora_duplicate_check.py` acts as a linter-category tool).

## Classification algorithm

For each detected tool, assign a category using this priority:

1. **Exact match** against detection patterns table above
2. **MCP prefix match** — `mcp_fallow_*` → Code Quality, `mcp_gitnexus_*` → Code Intelligence, etc.
3. **Description keyword match** — scan the tool's description for keywords: "lint", "format", "test", "deploy", "diagram", "search docs"
4. **Fallback** → "Other"

## Metrics to compute per tool

| Metric | Source | Meaning |
|--------|--------|---------|
| **Installed** | `tools_*.json` | Was the tool available to any agent? |
| **Times called** | `tool_call` events | How many times was it actually invoked? |
| **Success rate** | `tool_call` status field | % of calls with `status: "ok"` |
| **Total duration** | `tool_call` dur field | Cumulative execution time across all calls |
| **Agents using it** | Per-file tool_call events | Which agents invoked this tool? |
| **Tokens influenced** | Correlate with surrounding `llm_request` | Estimate: sum outputTokens of LLM calls within the same turn as tool calls |

## Influence assessment

Rate each tool category's influence on the session outcome:

### Direct influence (tools that produced deliverables)
- **Test Runners**: Did tests pass? How many test cycles? Did failures trigger fix loops?
- **Linters**: Did lint errors block commits? How many fix iterations?
- **Design Tools**: Were Figma frames created/updated? How many API calls?
- **Infrastructure**: Were resources provisioned? Deployments triggered?

### Indirect influence (tools that shaped agent behaviour)
- **Token Optimizers**: Compare cached vs uncached tokens. Estimate savings as `cachedTokens / (inputTokens + cachedTokens) * 100`.
- **Code Intelligence**: Did `gitnexus_impact` or `gitnexus_query` calls prevent regressions? Count impact-check → edit sequences.
- **Documentation**: Did doc fetches prevent hallucination? Count doc-fetch → correct-implementation sequences.
- **Language Servers**: Did diagnostics catch errors before test runs? Count diagnostic → fix sequences without test involvement.

### No influence (installed but unused)
Tools in `tools_*.json` that have zero `tool_call` events. Report these as "available but dormant" — they still consumed context tokens in the tool definition payload.

## Dormant tool cost estimation

Each tool definition in `tools_*.json` consumes prompt tokens. Estimate the overhead:

```python
def estimate_tool_definition_tokens(tools_json_path):
    """Rough estimate: 1 token ≈ 4 chars of JSON."""
    import os
    size_bytes = os.path.getsize(tools_json_path)
    return size_bytes // 4
```

Dormant tools (installed but never called) waste these tokens on every LLM call. Report the estimated waste.

## Extraction script

Use this comprehensive script to extract the full tooling ecosystem from a session directory. Run it once per session (not per JSONL file):

```bash
python3 -c "
import json, glob, os, sys, collections

session_dir = sys.argv[1]

# 1. Extract installed tools from tools_*.json
installed = {}
for f in sorted(glob.glob(os.path.join(session_dir, 'tools_*.json'))):
    with open(f) as fh:
        data = json.load(fh)
    for tool in data:
        name = tool.get('function', {}).get('name', tool.get('name', ''))
        if name and name not in installed:
            desc = tool.get('function', {}).get('description', tool.get('description', ''))
            installed[name] = desc[:200] if desc else ''

# 2. Extract tool calls from all JSONL files
called = collections.Counter()
call_status = collections.defaultdict(lambda: {'ok': 0, 'error': 0})
call_dur = collections.defaultdict(float)
call_agents = collections.defaultdict(set)

for f in glob.glob(os.path.join(session_dir, '*.jsonl')):
    fname = os.path.basename(f)
    if fname.startswith('title-'):
        continue
    agent = 'main'
    if fname.startswith('runSubagent-'):
        agent = fname.split('-', 1)[1].rsplit('-', 1)[0]
    with open(f) as fh:
        for line in fh:
            try:
                e = json.loads(line.strip())
            except:
                continue
            if e.get('type') == 'tool_call':
                name = e.get('name', 'unknown')
                called[name] += 1
                s = e.get('status', 'ok')
                call_status[name]['ok' if s == 'ok' else 'error'] += 1
                call_dur[name] += e.get('dur', 0)
                call_agents[name].add(agent)

# 3. Classify tools
CATEGORIES = {
    'Token Optimizers': ['rtk', 'caveman', 'prompt-compress', 'context-pruner'],
    'Code Intelligence': ['gitnexus', 'graphify', 'sourcegraph', 'codesearch'],
    'Linters & Formatters': ['eslint', 'prettier', 'dotnet_format', 'ruff', 'pylint', 'stylelint', 'biome'],
    'Test Runners': ['playwright', 'vitest', 'jest', 'xunit', 'nunit', 'tunit', 'pytest', 'runTests', 'run_playwright_code'],
    'Design Tools': ['figma', 'use_figma', 'stitch', 'adobe_xd'],
    'Project Management': ['atlassian', 'jira', 'confluence', 'linear', 'shortcut', 'azure_boards'],
    'Infrastructure': ['aspire', 'terraform', 'pulumi', 'bicep', 'docker'],
    'Documentation': ['microsoftdocs', 'microsoft_docs', 'microsoft_code_sample', 'devdocs'],
    'Language Servers': ['pylance', 'typescript', 'omnisharp', 'rust_analyzer', 'gopls'],
    'Code Quality': ['fallow', 'sonar', 'codeclimate', 'codecov'],
    'AI / ML Platforms': ['foundry', 'mlstudio', 'aitk', 'langsmith', 'wandb'],
    'Version Control': ['github', 'github-pull-request', 'git'],
    'Diagramming': ['mermaid', 'generate_diagram', 'd2', 'plantuml'],
    'Browser / UI': ['open_browser_page', 'click_element', 'screenshot_page', 'navigate_page'],
}

# MCP prefix mapping
MCP_PREFIX_MAP = {
    'fallow': 'Code Quality', 'gitnexus': 'Code Intelligence',
    'azure': 'Infrastructure', 'microsoftdocs': 'Documentation',
    'pylance': 'Language Servers', 'figma': 'Design Tools',
}

def classify(name):
    lo = name.lower()
    for cat, patterns in CATEGORIES.items():
        for p in patterns:
            if p in lo:
                return cat
    if lo.startswith('mcp_'):
        prefix = lo.split('_')[1] if '_' in lo[4:] else ''
        for pfx, cat in MCP_PREFIX_MAP.items():
            if prefix.startswith(pfx):
                return cat
    return 'Other'

# 4. Build output
all_tools = set(installed.keys()) | set(called.keys())
ecosystem = collections.defaultdict(list)

for name in sorted(all_tools):
    cat = classify(name)
    ecosystem[cat].append({
        'name': name,
        'description': installed.get(name, '')[:120],
        'installed': name in installed,
        'times_called': called.get(name, 0),
        'success_rate': round(call_status[name]['ok'] / max(called[name], 1) * 100) if called.get(name) else None,
        'total_dur_ms': round(call_dur.get(name, 0)),
        'agents': sorted(call_agents.get(name, set())),
        'status': 'active' if called.get(name, 0) > 0 else 'dormant'
    })

# Summary
active = sum(1 for t in all_tools if called.get(t, 0) > 0)
dormant = len(all_tools) - active
print(json.dumps({
    'total_tools_installed': len(installed),
    'total_tools_called': len(called),
    'active_tools': active,
    'dormant_tools': dormant,
    'categories': {cat: tools for cat, tools in sorted(ecosystem.items())},
    'category_summary': {cat: {'count': len(tools), 'active': sum(1 for t in tools if t['status']=='active'), 'total_calls': sum(t['times_called'] for t in tools)} for cat, tools in ecosystem.items()}
}, indent=2))
" "<session-dir>"
```

## Report section template

Insert this section **after "Skills Usage"** and **before "Errors Encountered"** in the main report:

```markdown
## Installed Tooling Ecosystem

### Overview

| Metric | Value |
|--------|-------|
| **Total tools installed** | N |
| **Tools actively used** | N (X%) |
| **Dormant tools (never called)** | N (X%) |
| **Tool categories represented** | N |
| **Estimated dormant tool token overhead** | ~NK tokens/call |

### Tools by Category

#### Category Name (N tools, M active)

| Tool | Status | Calls | Success | Duration | Used By | What It Did |
|------|--------|-------|---------|----------|---------|-------------|
| `tool_name` | active | N | 100% | Xs | Agent1, Agent2 | Brief description of what it did during the session |
| `tool_name` | dormant | 0 | — | — | — | Available but never invoked |

*(Repeat for each category that has at least one tool.)*

### Influence Assessment

| Category | Influence | Evidence |
|----------|-----------|----------|
| Token Optimizers | HIGH / MEDIUM / LOW / NONE | Saved ~XK cached tokens (Y% cache hit rate) |
| Code Intelligence | HIGH / MEDIUM / LOW / NONE | N impact checks before edits; prevented M potential regressions |
| Test Runners | HIGH / MEDIUM / LOW / NONE | N test runs; M failures triggered fix loops adding ~X min overhead |
| Linters & Formatters | HIGH / MEDIUM / LOW / NONE | N lint checks; M violations auto-fixed |
| Design Tools | HIGH / MEDIUM / LOW / NONE | N Figma operations; M frames created/updated |
| ... | ... | ... |

### Key Tooling Observations

1. **Observation** — what the tooling data reveals about session efficiency
2. **Observation** — which tools were most/least valuable
3. **Observation** — dormant tool overhead and optimisation opportunity
```

## How to narrate each tool

For each **active** tool, write the "What It Did" column as a brief, specific sentence based on actual `tool_call` events. Examples:

- `mcp_gitnexus_impact`: "Ran 4 blast-radius checks before symbol edits; all returned LOW risk"
- `mcp_fallow_audit`: "Audited 3 changed files for dead code; found 1 unused export"
- `runTests`: "Executed Vitest suite 3 times; 2 failures on first run led to a fix cycle"
- `mcp_microsoftdocs_microsoft_docs_search`: "Searched 2 queries for Azure Functions docs; results used in code generation"
- `eslint`: "Ran via PostToolUse hook 12 times; blocked 2 commits with lint errors"

For **dormant** tools, note their potential value: "Available for X but never needed during this session."
