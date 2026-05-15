# Skill File Analysis — Reference

This reference defines how to detect, attribute, and assess individual file loads within each skill directory. The session analyzer SKILL.md references this file for the **Skills Usage** report section.

## How skills work at the file level

A skill is a folder containing `SKILL.md` plus optional reference files and scripts:

```
.agents/skills/<skill-name>/
├── SKILL.md              ← always loaded first (entry point)
├── reference-a.md        ← may be loaded on demand
├── reference-b.md        ← may be loaded on demand
├── scripts/
│   └── helper.py         ← may be executed via run_in_terminal
└── templates/
    └── template.hbs      ← may be read during generation
```

When a `skill` tool_call loads a skill, the agent reads `SKILL.md`. That file may instruct the agent to read additional reference files or run scripts. These downstream reads/executions are **attributable** to the skill.

## Detection logic

### 1. Identify skill load events

A skill is loaded when a `tool_call` event has `name: "skill"`:

```json
{"type": "tool_call", "name": "skill", "attrs": {"args": "{\"skill\": \"agora-design-system\"}"}, "status": "ok", "ts": 1234567890, "dur": 150}
```

Extract: skill name, timestamp, duration (time to load SKILL.md), status.

### 2. Resolve skill directory paths

Skills live in known base directories. The `skill` tool_call result (`attrs.result`) typically contains the SKILL.md content, which reveals the file path. Additionally, scan `read_file` events for paths matching skill directory patterns:

```
.agents/skills/<name>/
.claude/skills/<name>/
.github/skills/<name>/
apm_modules/<org>/<pkg>/skills/<name>/
```

### 3. Attribute file reads to skills

After a `skill` tool_call at timestamp `T`, any `read_file` tool_call whose path falls within the skill's directory is **attributed** to that skill. Use temporal correlation:

- File reads occurring **after** the skill load and **before** the next skill load (or end of agent) are candidates
- Filter to paths that match the skill's directory prefix
- Also attribute `run_in_terminal` calls that execute scripts from the skill's directory

### 4. Attribute terminal executions to skills

Scripts within skill directories may be run via `run_in_terminal`. Match the command string against skill directory paths:

```
python .agents/skills/agora-design-system/scripts/agora.py tokens
```

→ attributed to skill `agora-design-system`.

## Extraction script

Run this against the session directory to extract per-skill file loading data:

```bash
python3 -c "
import json, glob, os, sys, collections, re

session_dir = sys.argv[1]

# Known skill base dirs (relative patterns)
SKILL_BASES = [
    r'\.agents/skills/([^/]+)/',
    r'\.claude/skills/([^/]+)/',
    r'\.github/skills/([^/]+)/',
    r'apm_modules/[^/]+/[^/]+/skills/([^/]+)/',
]

def extract_skill_name_from_path(path):
    \"\"\"Extract skill name from a file path matching known skill directories.\"\"\"
    for pattern in SKILL_BASES:
        m = re.search(pattern, path)
        if m:
            return m.group(1)
    return None

def get_skill_dir_prefix(path):
    \"\"\"Get the skill directory prefix from a file path.\"\"\"
    for pattern in SKILL_BASES:
        m = re.search(pattern, path)
        if m:
            return path[:m.end()]
    return None

# Process all JSONL files
skills = {}  # skill_name -> {loads, files, scripts, ...}

for f in sorted(glob.glob(os.path.join(session_dir, '*.jsonl'))):
    fname = os.path.basename(f)
    if fname.startswith('title-'):
        continue
    agent = 'main'
    if fname.startswith('runSubagent-'):
        agent = fname.split('-', 1)[1].rsplit('-', 1)[0]

    events = []
    with open(f) as fh:
        for line in fh:
            try:
                events.append(json.loads(line.strip()))
            except:
                continue

    # Pass 1: find skill load events and their timestamps
    skill_loads = []  # [(ts, skill_name, status, dur, agent)]
    for e in events:
        if e.get('type') == 'tool_call' and e.get('name') == 'skill':
            args = json.loads(e.get('attrs', {}).get('args', '{}'))
            sname = args.get('skill', 'unknown')
            skill_loads.append((e.get('ts', 0), sname, e.get('status', 'ok'), e.get('dur', 0), agent))

            if sname not in skills:
                skills[sname] = {
                    'loads': [],
                    'files_read': [],
                    'scripts_run': [],
                    'total_load_dur_ms': 0,
                    'total_file_read_dur_ms': 0,
                    'total_file_bytes': 0,
                    'agents': set(),
                    'errors': 0,
                }
            skills[sname]['loads'].append({
                'agent': agent, 'ts': e.get('ts', 0),
                'status': e.get('status', 'ok'), 'dur_ms': e.get('dur', 0)
            })
            skills[sname]['total_load_dur_ms'] += e.get('dur', 0)
            skills[sname]['agents'].add(agent)
            if e.get('status') == 'error':
                skills[sname]['errors'] += 1

    # Pass 2: attribute read_file and run_in_terminal to skills
    for e in events:
        if e.get('type') != 'tool_call':
            continue
        ts = e.get('ts', 0)
        attrs = e.get('attrs', {})

        if e.get('name') == 'read_file':
            args = json.loads(attrs.get('args', '{}'))
            fpath = args.get('filePath', '')
            sname = extract_skill_name_from_path(fpath)
            if sname and sname in skills:
                # Estimate bytes from result length
                result_len = len(attrs.get('result', ''))
                rel_path = fpath.split('skills/' + sname + '/')[-1] if ('skills/' + sname + '/') in fpath else os.path.basename(fpath)
                skills[sname]['files_read'].append({
                    'file': rel_path,
                    'full_path': fpath,
                    'agent': agent,
                    'dur_ms': e.get('dur', 0),
                    'bytes': result_len,
                    'status': e.get('status', 'ok'),
                    'ts': ts
                })
                skills[sname]['total_file_read_dur_ms'] += e.get('dur', 0)
                skills[sname]['total_file_bytes'] += result_len

        elif e.get('name') == 'run_in_terminal':
            args_str = attrs.get('args', '{}')
            args = json.loads(args_str) if isinstance(args_str, str) else args_str
            cmd = args.get('command', '')
            sname = extract_skill_name_from_path(cmd)
            if sname and sname in skills:
                # Extract script filename from command
                script = cmd.split('skills/' + sname + '/')[-1].split()[0] if ('skills/' + sname + '/') in cmd else cmd[:80]
                skills[sname]['scripts_run'].append({
                    'script': script,
                    'command': cmd[:200],
                    'agent': agent,
                    'dur_ms': e.get('dur', 0),
                    'status': e.get('status', 'ok'),
                    'ts': ts
                })

# Build output
output = {}
for sname, data in sorted(skills.items()):
    # Deduplicate files read (same file may be read multiple times)
    unique_files = {}
    for fr in data['files_read']:
        key = fr['file']
        if key not in unique_files:
            unique_files[key] = {'file': key, 'reads': 0, 'total_bytes': 0, 'agents': set(), 'total_dur_ms': 0}
        unique_files[key]['reads'] += 1
        unique_files[key]['total_bytes'] = max(unique_files[key]['total_bytes'], fr['bytes'])
        unique_files[key]['agents'].add(fr['agent'])
        unique_files[key]['total_dur_ms'] += fr['dur_ms']

    output[sname] = {
        'times_loaded': len(data['loads']),
        'load_agents': sorted(data['agents']),
        'errors': data['errors'],
        'total_load_dur_ms': data['total_load_dur_ms'],
        'files_read': [{
            'file': v['file'],
            'reads': v['reads'],
            'bytes': v['total_bytes'],
            'agents': sorted(v['agents']),
            'dur_ms': v['total_dur_ms'],
        } for v in unique_files.values()],
        'total_unique_files': len(unique_files),
        'total_file_reads': len(data['files_read']),
        'total_file_bytes': data['total_file_bytes'],
        'total_file_read_dur_ms': data['total_file_read_dur_ms'],
        'scripts_run': [{
            'script': s['script'],
            'command': s['command'],
            'agent': s['agent'],
            'dur_ms': s['dur_ms'],
            'status': s['status'],
        } for s in data['scripts_run']],
        'total_scripts_run': len(data['scripts_run']),
    }

# Summary
total_skills = len(output)
total_files_loaded = sum(s['total_unique_files'] for s in output.values())
total_reads = sum(s['total_file_reads'] for s in output.values())
total_bytes = sum(s['total_file_bytes'] for s in output.values())
skills_with_refs = sum(1 for s in output.values() if s['total_unique_files'] > 1)
skills_entry_only = sum(1 for s in output.values() if s['total_unique_files'] <= 1)

print(json.dumps({
    'summary': {
        'total_skills_loaded': total_skills,
        'total_unique_files_read': total_files_loaded,
        'total_file_read_events': total_reads,
        'total_bytes_loaded': total_bytes,
        'skills_with_reference_files': skills_with_refs,
        'skills_entry_only': skills_entry_only,
    },
    'skills': output
}, indent=2, default=lambda x: sorted(x) if isinstance(x, set) else str(x)))
" "<session-dir>"
```

## Metrics reference

### Per-skill metrics

| Metric | Description |
|--------|-------------|
| **Times loaded** | How many `skill` tool_calls loaded this skill (may be >1 if multiple agents load it) |
| **Loaded by** | Which agents loaded this skill |
| **Load duration** | Time spent in the `skill` tool_call itself (reading SKILL.md) |
| **Files read** | List of files within the skill directory that were read via `read_file` |
| **Unique files** | Count of distinct files read (deduplicated) |
| **Total reads** | Total `read_file` calls into this skill's directory (includes re-reads) |
| **Bytes loaded** | Total bytes read from skill files (proxy for context consumed) |
| **File read duration** | Cumulative time spent reading skill files |
| **Scripts executed** | Terminal commands that ran scripts from the skill's directory |
| **Errors** | Skill load or file read failures |

### Per-file metrics (within a skill)

| Metric | Description |
|--------|-------------|
| **File** | Relative path within the skill directory |
| **Reads** | How many times this file was read (re-reads suggest reference lookups) |
| **Bytes** | Size of file content loaded into context |
| **Agents** | Which agents read this file |
| **Duration** | Time spent reading this file |

### Derived metrics

| Metric | Formula | Insight |
|--------|---------|---------|
| **Reference depth** | unique files / skill | >1 means the skill used reference files beyond SKILL.md |
| **Re-read ratio** | total reads / unique files | >1 means files were re-read (suggests complex multi-step skill usage) |
| **Bytes per skill** | total bytes / skills loaded | Average context load per skill |
| **Script utilisation** | scripts run > 0 | Whether the skill's scripts were actually executed |
| **Cross-agent sharing** | skills loaded by >1 agent | Skills that provided consistent context across the pipeline |

## Report section template

This replaces the simple "Skills Usage" table in the main report:

```markdown
## Skills Usage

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

#### `skill-name` — loaded N time(s) by Agent1, Agent2

| File | Reads | Size | Read By | Purpose |
|------|-------|------|---------|---------|
| `SKILL.md` | 1 | ~XK | Agent1 | Entry point — skill instructions and rules |
| `reference-a.md` | 2 | ~YK | Agent1, Agent2 | Taxonomy and extraction script for X |
| `scripts/helper.py` | — | — | Agent1 (exec) | Executed: `python scripts/helper.py tokens` |

**Load cost**: ~ZK bytes total (~WK estimated tokens)
**Scripts executed**: N — `command summary`
**Influence**: Brief assessment — e.g. "Provided component catalogue; all 5 components used AgoraDS primitives"

*(Repeat for each loaded skill, ordered by total bytes descending.)*

### Skill File Heatmap

| Skill | SKILL.md | Ref files read | Scripts run | Total bytes | Agents |
|-------|----------|---------------|-------------|-------------|--------|
| `agora-design-system` | ✓ | 3 | 1 | ~45K | Dev, Tester |
| `accessibility` | ✓ | 0 | 0 | ~12K | Dev, Tester, Reviewer |
| `react-development` | ✓ | 1 | 0 | ~18K | Dev |
| ... | ... | ... | ... | ... | ... |

**Total skill context**: ~XK bytes (~YK estimated tokens), X% of total input tokens.

### Observations

1. **Observation** — which skills loaded the most reference files and why
2. **Observation** — re-read patterns (skills consulted multiple times during fix cycles)
3. **Observation** — skills loaded but whose reference files were never accessed (SKILL.md only)
4. **Observation** — cross-agent consistency (same skills loaded by multiple agents)
```

## Estimating token cost of skill files

Skill file content loaded via `read_file` enters the agent's context and consumes input tokens. Estimate:

```
estimated_tokens ≈ bytes_loaded / 4
```

This is a rough approximation (1 token ≈ 4 bytes for English text/code). Report both bytes and estimated tokens.

Compare skill token cost against total session input tokens to show what percentage of context was skill-originated:

```
skill_context_ratio = estimated_skill_tokens / total_input_tokens * 100
```

## Narration guidelines

For each skill, write a **Purpose** column entry that explains what the skill contributed. Derive from the skill name and the files it loaded:

| Skill | Typical purpose |
|-------|----------------|
| `agora-design-system` | Component catalogue, tokens, and AgoraDS compliance rules |
| `accessibility` | WCAG 2.2 audit rules, ARIA patterns, a11y test helpers |
| `react-development` | React patterns, hooks, component structure conventions |
| `playwright-cli` | E2E test patterns, Playwright API reference, config templates |
| `agora-layout-design` | Page layout blueprints, section patterns, responsive rules |
| `figma-use` | Figma Plugin API reference for read/write operations |
| `figma-generate-design` | Full-page Figma generation workflow and conventions |
| `atlassian-api` | Jira/Confluence fetch scripts and API patterns |
| `gitnexus-*` | Codebase intelligence — impact analysis, exploration, debugging, refactoring |
| *(custom)* | Derive from SKILL.md description or file content |

For **scripts executed**, summarise what the script did based on the command and its output (if captured in `attrs.result`).
