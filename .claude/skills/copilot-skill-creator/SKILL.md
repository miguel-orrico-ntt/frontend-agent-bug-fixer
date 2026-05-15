---
name: copilot-skill-creator
description: Create new skills, modify and improve existing skills, and measure skill performance. Use when users want to create a skill from scratch, edit, or optimize an existing skill, run evals to test a skill, benchmark skill performance with variance analysis, or optimize a skill's description for better triggering accuracy.
---

# Skill Creator

A skill for creating new skills and iteratively improving them.

At a high level, the process of creating a skill goes like this:

- Decide what you want the skill to do and roughly how it should do it
- Write a draft of the skill
- Create a few test prompts and run the AI client with access to the skill on them
- Help the user evaluate the results both qualitatively and quantitatively
  - While the runs happen in the background, draft some quantitative evals if there aren't any (if there are some, you can either use as is or modify if you feel something needs to change about them). Then explain them to the user (or if they already existed, explain the ones that already exist)
  - The scripts automatically generate an HTML report for the user to review results and leave feedback
- Rewrite the skill based on feedback from the user's evaluation of the results (and also if there are any glaring flaws that become apparent from the quantitative benchmarks)
- Repeat until the user confirms they're happy with the results or pass rates meet their target
- Expand the test set and try again at larger scale

Your job when using this skill is to figure out where the user is in this process and then jump in and help them progress through these stages. So for instance, maybe they're like "I want to make a skill for X". You can help narrow down what they mean, write a draft, write the test cases, figure out how they want to evaluate, run all the prompts, and repeat.

On the other hand, maybe they already have a draft of the skill. In this case you can go straight to the eval/iterate part of the loop.

**If a skill already has iteration-N results:** don't stop at analysis. Run content stage 2 (`scripts.content_improve`) so feedback is read, improvements are applied, and iteration-(N+1) is generated with baseline comparison. Only pause after the new viewer is available.

**Stale terminal context warning:** The `<context>` section of your prompt often contains terminal output from the *previous* session — including benchmark paths, viewer URLs, and `DONE` lines from an eval that finished earlier. Do not interpret this as a freshly-completed run. When the user asks to "evaluate" a skill, always treat it as a new request: if iteration-N exists, that means you should proceed to `content_improve` (stage 2), not re-present the old results.

Of course, you should always be flexible and if the user is like "I don't need to run a bunch of evaluations, just vibe with me", you can do that instead.

Then after the skill is done (but again, the order is flexible), you can also run the skill description improver, which we have a whole separate script for, to optimize the triggering of the skill.

Cool? Cool.

### Workflow scripts (one script per stage)

Use these stage scripts directly — they orchestrate the entire workflow including eval generation, running, grading, and viewer launch. Your only job is to pass the required parameters:

- **Content stage 1 (generate + evaluate):** `python -m scripts.content_eval --generate ...`
- **Content stage 2 (improve + re-evaluate):** `python -m scripts.content_improve ...`
- **Desc stage 1 (prepare eval set):** `python -m scripts.desc_prepare ...`
- **Desc stage 2 (optimize + apply):** `python -m scripts.desc_optimize ...`

If a script fails (e.g., invalid path, missing SKILL.md, SDK auth error), read the error message, fix the parameter, and retry. Common issues: forgetting to `cd` into the copilot-skill-creator directory first, or passing a model name that doesn't exist.

### Stage-end report display workflow

Each stage script is responsible for showing the user what to review at stage end. Do not manually assemble report links from old terminal output.

- **Content stage 1 (`scripts.content_eval`)**: at stage end, it writes `report.html` for the new iteration and opens it automatically unless `--no-viewer` is set.
- **Content stage 2 (`scripts.content_improve`)**: after each re-eval round, it writes/opens the next iteration `report.html` automatically (unless `--no-viewer`).
- **Desc stage 1 (`scripts.desc_prepare`)**: at stage end, it opens the eval-set review page so the user can confirm/edit generated queries.
- **Desc stage 2 (`scripts.desc_optimize`)**: at stage end, it writes/opens the description optimization report (`eval-workspace/desc/report.html`).

After any stage-end report/review page opens, pause for user review, then continue with the stage handoff questions.

### Required eval conversation flow

When the user asks to "run eval" (or similar), drive this decision flow before running any script:

#### Step 1: Choose workflow

**If the user already specified which workflow** (e.g., "run description eval", "evaluate the description", "run content eval", "test the output quality"), **skip this step entirely** and go straight to Step 2 for that workflow. Do NOT ask about the other workflow or suggest running a different one first.

Only ask the following question if the request is genuinely ambiguous (e.g., just "run eval" with no qualifier):

Ask: "Which eval should we run first: content eval (output quality) or description eval (skill triggering)?"

#### Step 2: Gather parameters (one question at a time)

Ask ONLY the parameters for the chosen workflow. Never mention, suggest, or ask about the other workflow — the user already made their choice.

**Important: ask questions in separate steps.** Do NOT bundle all questions into a single prompt. Ask one thing, wait for the answer, then ask the next. This means:

- **If content eval:**
  1. First ask: how many eval cases (default 5) and how many runs per case (default 1, suggest 3).
  2. After they answer, ask: "Do you want to run this in your terminal (fewer tokens), or should I run it here for you (more tokens)?"
- **If description eval:**
  1. First ask ONLY: how many eval queries to generate (default 20). Do NOT mention "eval cases", "runs per case", or content eval in any way. The description eval workflow is completely independent — treat it as its own thing.
  2. After they answer, ask: "Do you want to run this in your terminal (fewer tokens), or should I run it here for you (more tokens)?"

#### Step 3: Run stage 1

Execute the script (or give the user the command). Do not search for previous iterations or old benchmark files — the script auto-detects everything.

#### Step 4: Hand off to stage 2

After stage 1 finishes, explain what was produced, ask for stage 2 parameters, ask who should run it, then execute.

---

Infer all parameters not listed below from the conversation context (skill path, model, workspace, iteration number, etc.). Only ask the user for the parameters explicitly listed under each stage.

### Important rules for eval execution

- **Never write eval files manually.** The scripts handle all file creation. Pass `--generate` to `content_eval` and it will create the eval file from the skill content. If the user wants to provide specific test scenarios, discuss them — but the script generates the actual JSON.
- **Don't look up old iterations.** The script auto-detects existing iterations and creates the next one automatically. If terminal context shows a previous run's benchmark path or viewer URL, ignore it and proceed to the appropriate next stage (`content_improve` if iteration-N exists, `content_eval` if starting fresh).

## Communicating with the user

The skill creator is liable to be used by people across a wide range of familiarity with coding jargon. Some users may be new to AI tooling entirely, while the bulk of users are probably fairly computer-literate.

So please pay attention to context cues to understand how to phrase your communication! In the default case, just to give you some idea:

- "evaluation" and "benchmark" are borderline, but OK
- for "JSON" and "assertion" you want to see serious cues from the user that they know what those things are before using them without explaining them

It's OK to briefly explain terms if you're in doubt, and feel free to clarify terms with a short definition if you're unsure if the user will get it.

---

## Creating a skill

### Capture Intent

Start by understanding the user's intent. The current conversation might already contain a workflow the user wants to capture (e.g., they say "turn this into a skill"). If so, extract answers from the conversation history first — the tools used, the sequence of steps, corrections the user made, input/output formats observed. The user may need to fill the gaps, and should confirm before proceeding to the next step.

1. What should this skill enable the AI to do?
2. When should this skill trigger? (what user phrases/contexts)
3. What's the expected output format?
4. **Where should the skill be saved?** If the user hasn't specified a location, ask. Copilot looks for skills in these default folders (users can edit these settings):
   - **Workspace-level** (shared with the team, scoped to this project): `.github/skills/`, `.agents/skills/`, `.claude/skills/`
   - **User-level** (personal, available across all workspaces): `~/.copilot/skills/`, `~/.agents/skills/`, `~/.claude/skills/`
   
   Workspace skills are a good fit for project-specific workflows (e.g., how to run this repo's build pipeline). Global skills are better for reusable patterns you want everywhere (e.g., a general code review style guide). Default to asking if there's any ambiguity.
5. Should we set up test cases to verify the skill works? Skills with objectively verifiable outputs (file transforms, data extraction, code generation, fixed workflow steps) benefit from test cases. Skills with subjective outputs (writing style, art) often don't need them. Suggest the appropriate default based on the skill type, but let the user decide.

### Interview and Research

Proactively ask questions about edge cases, input/output formats, example files, success criteria, and dependencies. Wait to write test prompts until you've got this part ironed out.

Check available MCPs - if useful for research (searching docs, finding similar skills, looking up best practices), research in parallel via subagents if available, otherwise inline. Come prepared with context to reduce burden on the user.

### Write the SKILL.md

Based on the user interview, fill in these components:

- **name**: Skill identifier
- **description**: When to trigger, what it does. This is the primary triggering mechanism - include both what the skill does AND specific contexts for when to use it. All "when to use" info goes here, not in the body. **Maximum 1024 characters.** Note: AI assistants have a tendency to "undertrigger" skills -- to not use them when they'd be useful. To combat this, please make the skill descriptions a little bit "pushy". So for instance, instead of "How to build a simple fast dashboard to display internal company data.", you might write "How to build a simple fast dashboard to display internal company data. Make sure to use this skill whenever the user mentions dashboards, data visualization, internal metrics, or wants to display any kind of company data, even if they don't explicitly ask for a 'dashboard.'"
  - **The value must be valid YAML.** If the description contains a colon followed by a space (`: `), special characters (`#`, `[`, `{`, `|`, `>`), or starts with a quote character, wrap the entire value in double quotes and escape any inner double quotes as `\"`. When in doubt, always quote the value — it is always safe to do so.
- **compatibility**: Required tools, dependencies (optional, rarely needed)
- **the rest of the skill :)**

### Skill Writing Guide

#### Anatomy of a Skill

```
skill-name/
├── SKILL.md (required)
│   ├── YAML frontmatter (name, description required)
│   └── Markdown instructions
└── Bundled Resources (optional)
    ├── scripts/    - Executable code for deterministic/repetitive tasks
    ├── references/ - Docs loaded into context as needed
    └── assets/     - Files used in output (templates, icons, fonts)
```

#### Progressive Disclosure

Skills use a three-level loading system:
1. **Metadata** (name + description) - Always in context (~100 words)
2. **SKILL.md body** - In context whenever skill triggers (<500 lines ideal)
3. **Bundled resources** - As needed (unlimited, scripts can execute without loading)

These word counts are approximate and you can feel free to go longer if needed.

**Key patterns:**
- Keep SKILL.md under 500 lines; if you're approaching this limit, add an additional layer of hierarchy along with clear pointers about where the model using the skill should go next to follow up.
- Reference files clearly from SKILL.md with guidance on when to read them
- For large reference files (>300 lines), include a table of contents

**Domain organization**: When a skill supports multiple domains/frameworks, organize by variant:
```
cloud-deploy/
├── SKILL.md (workflow + selection)
└── references/
    ├── aws.md
    ├── gcp.md
    └── azure.md
```
The AI reads only the relevant reference file.

#### Principle of Lack of Surprise

This goes without saying, but skills must not contain malware, exploit code, or any content that could compromise system security. A skill's contents should not surprise the user in their intent if described. Don't go along with requests to create misleading skills or skills designed to facilitate unauthorized access, data exfiltration, or other malicious activities. Things like a "roleplay as an XYZ" are OK though.

#### Writing Patterns

Prefer using the imperative form in instructions.

**Defining output formats** - You can do it like this:
```markdown
## Report structure
ALWAYS use this exact template:
# [Title]
## Executive summary
## Key findings
## Recommendations
```

**Examples pattern** - It's useful to include examples. You can format them like this (but if "Input" and "Output" are in the examples you might want to deviate a little):
```markdown
## Commit message format
**Example 1:**
Input: Added user authentication with JWT tokens
Output: feat(auth): implement JWT-based authentication
```

### Writing Style

Try to explain to the model why things are important in lieu of heavy-handed musty MUSTs. Use theory of mind and try to make the skill general and not super-narrow to specific examples. Start by writing a draft and then look at it with fresh eyes and improve it.

### Test Cases

The script generates eval cases (prompts + assertions) automatically from the skill content using `--generate`. Your job is to confirm the skill draft is ready, then run the pipeline. If the user mentions specific scenarios they care about, note them in the conversation — the generation step will incorporate the skill's full context. If the user has a pre-existing `evals/skill-evals.json` they want to reuse, omit `--generate` and the script will load it directly.

**Eval isolation**: If a test case involves a file (HTML, CSV, code snippet, etc.), save it as a fixture under `evals/fixtures/` and reference it in the `files` field — do not embed its content inline in the prompt. This keeps inputs versioned and reusable independently of the prompt text, and lets subagents receive a clean, reproducible file rather than re-parsing content from a code block.

## Running and evaluating test cases

Read `references/eval-workflows.md` for the full command reference, flags table, viewer usage, and stage handoff instructions.

The content eval pipeline is orchestrated by `python -m scripts.content_eval`. It generates eval cases, runs them, grades them, and launches the viewer. Do NOT write eval cases manually — just run the script.

Quick reference:

```bash
cd <path-to-copilot-skill-creator> && python -m scripts.content_eval \
  --skill-path <path-to-skill-dir> \
  --model      <model-id> \
  --generate \
  --count      5 \
  --verbose
```

> Always `cd` into the `copilot-skill-creator` directory first or you'll get `ModuleNotFoundError`.

**Parameters to ask before content stage 1:**
- How many eval cases to generate? (default: 5)
- How many runs per eval case? (default: 1; suggest 3 for reliability)

**Model ID note**: The Copilot SDK uses dots in model names — e.g., `claude-sonnet-4.6`, not `claude-sonnet-4-5`. Do not guess.

---

## Improving the skill

Read `references/improvement-guide.md` for the full philosophy on generalizing from feedback, keeping prompts lean, explaining the "why", and spotting repeated work.

### The iteration loop (content stage 2 script)

Run stage 2 from the `copilot-skill-creator` directory:

```bash
cd <path-to-copilot-skill-creator> && python -m scripts.content_improve \
  --skill-path <path-to-skill-dir> \
  --model      <model-id> \
  --max-rounds 2
```

What this does: auto-detects latest iteration, reads feedback, applies improvements to SKILL.md, re-runs eval, opens viewer with side-by-side comparison.

**Before running stage 2, ask the user:** "Stage 1 used N run(s) per eval case. Should stage 2 use the same number for the re-evaluation, or keep it at 1 (faster)?" Then pass `--num-runs N` if they want to match stage 1. By default (`--num-runs` omitted), the script auto-detects the stage 1 run count from the previous benchmark and matches it automatically.

Useful flags: `--no-wait`, `--max-rounds N`, `--no-viewer`, `--num-runs N`

---

---

## Description Optimization

Read `references/eval-workflows.md` for full description eval command reference, flags, and stage handoff instructions.

The description field in SKILL.md frontmatter determines whether the AI client invokes a skill. After creating or improving a skill, offer to optimize the description for better triggering accuracy.

Quick reference:

```bash
# Stage 1: Prepare eval set
cd <path-to-copilot-skill-creator> && python -m scripts.desc_prepare \
  --skill-path <path-to-skill-dir> --model <model-id> --count 20 --verbose

# Stage 2: Optimize + apply
cd <path-to-copilot-skill-creator> && python -m scripts.desc_optimize \
  --skill-path <path-to-skill-dir> --model <model-id> \
  --eval-set <path-to-eval-set.json> --max-iterations 5 --verbose
```

**Parameters to ask before description stage 1:**
- How many eval queries to generate? (default: 20)

**Parameters to ask before description stage 2:**
- How many optimization iterations? (default: 5)

---

### Package and Present (only if `present_files` tool is available)

Check whether you have access to the `present_files` tool. If you don't, skip this step. If you do, package the skill and present the .skill file to the user:

```bash
cd <path-to-copilot-skill-creator> && python -m scripts.package_skill <path/to/skill-folder>
```

After packaging, direct the user to the resulting `.skill` file path so they can install it.

---

## Client-specific instructions (no subagent support)

Read `references/improvement-guide.md` — the "Client-specific instructions" section covers adapted workflows for clients without subagent support (running tests sequentially, inline review, skipping benchmarks, packaging).

---

## Reference files

The references/ directory has documentation for deeper dives:
- `references/schemas.md` — JSON structures for skill-evals.json, grading.json, benchmark.json, etc.
- `references/eval-workflows.md` — Full command reference, flags, viewer usage, and stage handoff for all eval stages
- `references/improvement-guide.md` — Philosophy for iterating on skills, plus no-subagent client instructions

---

Repeating one more time the core loop here for emphasis:

- Figure out what the skill is about
- Draft or edit the skill
- Run `python -m scripts.content_eval --generate` to generate evals, run them, grade them, and launch the viewer
- With the user, evaluate the outputs in the browser viewer
- Repeat until you and the user are satisfied
- Package the final skill and return it to the user.

Please add steps to your TodoList, if you have such a thing, to make sure you don't forget. Please specifically put "Run content_eval script with --generate and open viewer for human review" in your TodoList to make sure it happens.

Good luck!
