# Eval Workflow Reference

Detailed command reference, flags, and stage handoff instructions for all eval workflows.

## Content Eval — Stage 1 (`scripts.content_eval`)

The content eval pipeline is fully orchestrated by a single Python script. It generates eval cases, runs them via the Copilot SDK, grades them, and launches a self-contained HTML report. Do NOT write eval cases manually — just run the script.

Run **from the `copilot-skill-creator` directory** (the `scripts` package lives there):

```bash
cd <path-to-copilot-skill-creator> && python -m scripts.content_eval \
  --skill-path <path-to-skill-dir> \
  --model      <model-id> \
  --generate \
  --count      5 \
  --verbose
```

> **Note:** Always `cd` into the `copilot-skill-creator` directory first. Running `python -m scripts.content_eval` from any other directory will fail with `ModuleNotFoundError: No module named 'scripts'`.

**Workspace layout:** The script creates an `eval-workspace/` folder inside the skill directory (`<skill-path>/eval-workspace/`). Each run creates the next `iteration-N` subdirectory automatically (iteration numbers are auto-detected from existing directories). You never need to look for or specify the iteration number — just run the command and the script handles it.

**The script handles the entire workflow:**
1. **Generate** eval cases from the skill (prompts + assertions) via a single SDK call (`--generate --count N`)
2. Saves them to `<skill-path>/eval-workspace/evals/skill-evals.json`
3. For each case, runs two configs in parallel: `with_skill` and `without_skill` (baseline)
4. Grades each run via the built-in grading pipeline
5. Aggregates results into `benchmark.json` with statistical analysis (CI95, Cohen's d)
6. Adds AI interpretation of results (unless `--no-interpret`)
7. Generates a self-contained HTML report and opens it in the browser

If the skill already has an `evals/skill-evals.json` (from a previous run or manual creation), omit `--generate` to reuse it.

**Parameters to ask before content stage 1:**
- How many eval cases to generate? (default: 5)
- How many runs per eval case? (default: 1; suggest 3 for reliability)

Infer everything else (skill path, model, workers, timeout) from context. The workspace and iteration are derived automatically from the skill path.

### How to present the command

1. Fill in all values from context — use the actual skill path, model ID, etc. Never leave `<placeholder>` tokens in the command you show.
2. Always prefix the command with `cd <absolute-path-to-copilot-skill-creator> &&`. The `scripts` package is only importable from that directory. Omitting the `cd` causes `ModuleNotFoundError: No module named 'scripts'`.
3. Do NOT add `tee` or any log redirection. Progress messages are printed directly to the terminal via stderr.
4. Tell the user the expected duration. Rough estimate: `num_evals × num_runs × 2 (configs) × ~1 min per run ÷ num_workers`. Round up and say "about X minutes".

### What to tell the user after giving the command

> The script will show a live progress panel in the terminal. When it finishes, it will automatically open the eval report in your browser. Review the results there — you can optionally leave feedback on individual runs (thumbs up/down + comments). When you're ready, come back here and we'll start stage 2 to improve the skill based on the results.

**What to wait for:** The user will return and confirm the report opened (or share results). At that point proceed to stage 2 handoff.

### Stage handoff after content stage 1

1. Explain what stage 1 produced (benchmark + viewer with per-run results).
2. Ask if they left any feedback in the viewer (optional — stage 2 can use it to guide improvements).
3. Explain that stage 2 (`scripts.content_improve`) will read any feedback, update SKILL.md, and re-run evaluation.
4. Ask for stage 2 parameters:
   - How many improve rounds? (default: 2)
5. Ask again who should start stage 2 (user terminal recommended for fewer tokens, or agent execution).

Infer everything else (skill path, model) from context. The workspace and iteration are derived automatically.

### Key flags

| Flag | Default | Purpose |
|------|---------|---------|
| `--generate` | off | Generate eval cases from skill content via SDK |
| `--count N` | 5 | Number of eval cases to generate (with `--generate`) |
| `--evals <path>` | `eval-workspace/evals/skill-evals.json` | Custom eval set location |
| `--num-runs N` | 1 | Runs per config (use 3 for statistical reliability) |
| `--num-workers N` | 2 | Max concurrent SDK sessions |
| `--timeout N` | 300 | Per-session timeout in seconds |
| `--skip-baseline` | off | Omit `without_skill` runs (faster iteration) |
| `--no-interpret` | off | Skip the LLM AI analysis step |
| `--no-viewer` | off | Skip launching the browser report |
| `--no-tui` | off | Disable Rich TUI; fall back to plain scrolling log output |
| `--static <path>` | auto | Write standalone HTML to a specific path (default writes to iteration dir) |
| `--previous-workspace <path>` | none | Link to previous iteration for side-by-side diff in report |

### Viewer usage

The script generates a self-contained `report.html` file in the iteration directory and opens it in the browser.

**The report shows these tabs:**
- **Outputs**: Click through each eval case, review skill outputs, see transcripts
- **Benchmark**: Pass rates, timing, token usage per config with per-eval breakdowns
- **Analysis**: AI interpretation of results (markdown formatted)
- **Skill Diff**: Unified diff showing what changed from the previous iteration (if available)
- **Next Steps**: Threshold-based recommendations for next actions

**What to tell the user**: "The results are in your browser. The Outputs tab shows each test case; the Benchmark tab shows quantitative comparison; the Analysis tab has an AI interpretation. When you're done reviewing, come back and we'll improve the skill."

For **iteration 2+**, the script auto-detects the previous iteration and includes the skill diff and comparison data in the report. You don't need to pass `--previous-workspace` manually when using `content_improve` — it handles this automatically.

**What to wait for:** The user will return and confirm they've reviewed the report (or share results). At that point proceed to stage 2 handoff.

---

## Content Eval — Stage 2 (`scripts.content_improve`)

Run stage 2 from the `copilot-skill-creator` directory:

```bash
cd <path-to-copilot-skill-creator> && python -m scripts.content_improve \
  --skill-path <path-to-skill-dir> \
  --model      <model-id> \
  --max-rounds 2
```

What this stage script does:
1. Auto-detects the latest iteration from `<skill-path>/eval-workspace/`
2. Waits for (or reads) `feedback.json` in that iteration
3. Builds an improvement plan from user feedback + run artifacts + AI benchmark analysis
4. Applies edits to `SKILL.md`
5. Re-runs content eval into the next iteration automatically (matching stage 1 `num_runs` by default)
6. Opens the report with skill diff showing changes from the previous iteration

Useful flags:
- `--no-wait` — skip polling and use the current `feedback.json` immediately
- `--max-rounds N` — run multiple improve/re-eval rounds in one command
- `--num-runs N` — override runs per eval case for re-evaluation (default: auto-detect from stage 1)
- `--no-viewer` — skip opening the browser report
- `--static <path>` — write report HTML to a custom path
- `--output <path>` — write results JSON summary to this file
- `--no-tui` — disable Rich TUI, use plain log output

**After content stage 2 completes (required):** Ask whether to start the description eval workflow next.

---

## Description Eval — Stage 1 (`scripts.desc_prepare`)

Run from the `copilot-skill-creator` directory:

```bash
cd <path-to-copilot-skill-creator> && python -m scripts.desc_prepare \
  --skill-path <path-to-skill-dir> \
  --model      <model-id> \
  --count      20 \
  --verbose
```

What stage 1 does:
1. Generates a mixed eval set (should-trigger + should-not-trigger queries)
2. Produces an eval set JSON for stage 2

Key stage-1 flags:
- `--eval-set <path>`: use an existing eval set instead of generating
- `--skip-review`: skip browser review and continue with generated set
- `--no-tui`: disable Rich TUI

**Parameters to ask before description stage 1:**
- How many eval queries to generate? (default: 20)

Infer everything else (skill path, model, output path) from context.

For stage 1, tell the user the script will open a review page in the browser when done — they should review the generated queries and come back.

### Stage handoff after description stage 1

1. Explain that stage 1 produced the reviewed eval set JSON.
2. Explain that stage 2 (`scripts.desc_optimize`) runs optimization iterations and applies the best description.
3. Ask for stage 2 parameters:
   - How many optimization iterations? (default: 5)
4. Ask again who should start stage 2 (user terminal recommended for fewer tokens, or agent execution).

Infer everything else (skill path, model, eval-set path) from context.

---

## Description Eval — Stage 2 (`scripts.desc_optimize`)

Run from the `copilot-skill-creator` directory:

```bash
cd <path-to-copilot-skill-creator> && python -m scripts.desc_optimize \
  --skill-path <path-to-skill-dir> \
  --model      <model-id> \
  --eval-set   <path-to-eval-set.json> \
  --max-iterations 5 \
  --verbose
```

What stage 2 does:
1. Runs the optimization loop on the eval set
2. Selects the best description by score
3. Applies best description to SKILL.md (unless `--no-apply`)
4. Prints before/after summary and score

Key stage-2 flags:
- `--no-apply`: evaluate but don't write the best description to SKILL.md
- `--no-tui`: disable Rich TUI
- `--max-iterations N`: cap optimization rounds

For stage 2, tell the user the script will print a before/after summary with the best score when done.

**After description stage 2 completes (required):** Ask whether to start the content eval workflow next.

---

## Eval set format (description eval)

```json
[
  {"query": "the user prompt", "should_trigger": true},
  {"query": "another prompt", "should_trigger": false}
]
```

**What makes good eval queries**: Queries must be realistic — concrete, specific, and the kind a real user would type. Include file paths, personal context, column names, company names. A little backstory. Some in lowercase or with abbreviations. Should-not-trigger queries should be near-misses (adjacent domain, keyword overlap) rather than obviously irrelevant.

**How skill triggering works**: Skills are presented to the AI with name + description. The AI decides whether to consult a skill based on that description. AI clients typically only consult skills for complex tasks they can't handle on their own — simple one-step queries may not trigger reliably regardless of description quality. Design eval queries that are substantive enough that the AI would actually benefit from the skill.

---

## General notes

**Model ID note**: Use the model ID powering the current session. The Copilot SDK uses dots in model names — e.g., `claude-sonnet-4.6`, not `claude-sonnet-4-5`. Do not guess.

**Stage starter choice (required):** Always ask who should start each stage:
- **User terminal execution** (recommended, fewer tokens)
- **Agent execution** (more tokens)

Use this wording: "Do you want to run this in your terminal (fewer tokens), or should I run it here for you (more tokens)?"
