# Extraction Script — Reference

The main per-file metrics extraction script. Run this against each JSONL file (main + all subagent files) to extract session metrics in one pass.

## Usage

```bash
cat <file>.jsonl | python3 -c "
import json, sys, collections

stats = {
    'llm_calls': 0, 'input_tokens': 0, 'output_tokens': 0, 'cached_tokens': 0,
    'models': collections.Counter(), 'tool_calls': collections.Counter(),
    'hooks': collections.Counter(), 'hook_results': collections.Counter(),
    'skills_loaded': [], 'errors': [], 'turns': 0,
    'first_ts': float('inf'), 'last_ts': 0, 'agent_name': None, 'agent_dur': 0,
    'discovery': []
}

for line in sys.stdin:
    try:
        e = json.loads(line.strip())
    except:
        continue
    ts = e.get('ts', 0)
    stats['first_ts'] = min(stats['first_ts'], ts)
    stats['last_ts'] = max(stats['last_ts'], ts + e.get('dur', 0))
    t = e.get('type')
    a = e.get('attrs', {})

    if t == 'llm_request':
        stats['llm_calls'] += 1
        stats['input_tokens'] += a.get('inputTokens', 0)
        stats['output_tokens'] += a.get('outputTokens', 0)
        stats['cached_tokens'] += a.get('cachedTokens', 0)
        stats['models'][a.get('model', 'unknown')] += 1
    elif t == 'tool_call':
        stats['tool_calls'][e.get('name', 'unknown')] += 1
        if e.get('name') == 'skill':
            args = json.loads(a.get('args', '{}'))
            skill_name = args.get('skill', 'unknown')
            status = e.get('status', 'ok')
            stats['skills_loaded'].append({'skill': skill_name, 'status': status})
        if e.get('status') == 'error':
            stats['errors'].append({'tool': e.get('name'), 'ts': ts})
    elif t == 'hook':
        hook_name = a.get('command', '').split('/')[-1].split('.')[0] or e.get('name')
        stats['hooks'][hook_name] += 1
        stats['hook_results'][a.get('resultKind', 'unknown')] += 1
    elif t == 'turn_start':
        stats['turns'] += 1
    elif t == 'subagent':
        stats['agent_name'] = a.get('agentName')
        stats['agent_dur'] = e.get('dur', 0)
    elif t == 'discovery':
        stats['discovery'].append(a.get('details', '')[:150])

dur_ms = stats['last_ts'] - stats['first_ts'] if stats['first_ts'] != float('inf') else 0
print(json.dumps({
    'duration_ms': dur_ms,
    'duration_min': round(dur_ms / 60000, 1),
    'agent_name': stats['agent_name'],
    'agent_dur_ms': stats['agent_dur'],
    'llm_calls': stats['llm_calls'],
    'input_tokens': stats['input_tokens'],
    'output_tokens': stats['output_tokens'],
    'cached_tokens': stats['cached_tokens'],
    'models': dict(stats['models']),
    'tool_calls': dict(stats['tool_calls']),
    'total_tool_calls': sum(stats['tool_calls'].values()),
    'hooks_total': sum(stats['hooks'].values()),
    'hooks_by_name': dict(stats['hooks']),
    'hook_results': dict(stats['hook_results']),
    'skills_loaded': stats['skills_loaded'],
    'errors': stats['errors'],
    'turns': stats['turns'],
    'discovery': stats['discovery'][:5]
}, indent=2))
"
```

## Output fields

| Field | Type | Description |
|-------|------|-------------|
| `duration_ms` | number | Total time span from first to last event |
| `duration_min` | number | Duration in minutes (rounded to 1 decimal) |
| `agent_name` | string | Agent name (null for main thread) |
| `agent_dur_ms` | number | Agent-reported duration from `subagent` event |
| `llm_calls` | number | Count of `llm_request` events |
| `input_tokens` | number | Sum of `attrs.inputTokens` |
| `output_tokens` | number | Sum of `attrs.outputTokens` |
| `cached_tokens` | number | Sum of `attrs.cachedTokens` |
| `models` | object | Counter of model IDs → call count |
| `tool_calls` | object | Counter of tool name → call count |
| `total_tool_calls` | number | Sum of all tool calls |
| `hooks_total` | number | Total hook executions |
| `hooks_by_name` | object | Counter of hook script name → execution count |
| `hook_results` | object | Counter of result kind → count |
| `skills_loaded` | array | List of `{skill, status}` for each `skill` tool_call |
| `errors` | array | List of `{tool, ts}` for failed tool_calls |
| `turns` | number | Count of `turn_start` events |
| `discovery` | array | First 5 discovery event details (truncated) |

## How to use

1. Run against `main.jsonl` to get main-thread metrics
2. Run against each `runSubagent-*.jsonl` to get per-agent metrics
3. Skip `title-*.jsonl` files (title generation, not relevant)
4. Combine outputs in the report assembly step
