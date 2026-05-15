"""Eval case generation and parsing for content eval."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from scripts.utils import ProgressCallback, _emit_progress, _ts, call_copilot_text, parse_skill_md, parse_tagged_json, run_coro_sync

_SKILL_CONTENT_LIMIT = 6000


def _build_generation_prompt(
    skill_name: str,
    skill_description: str,
    skill_content: str,
    count: int,
) -> str:
    """Build the prompt that asks the model to generate eval cases."""
    skill_excerpt = skill_content[:_SKILL_CONTENT_LIMIT]
    return f"""You are generating test cases for an AI coding skill called "{skill_name}".

The skill's description is:
{skill_description}

The skill's full content:
---
{skill_excerpt}
---

Generate {count} realistic test prompts that a real user would send to an AI assistant when they need this skill. For each prompt, also write 5-8 assertions that can be objectively evaluated against the assistant's output.

Requirements:
- Prompts should be diverse — vary length, specificity, vocabulary, and scenario
- Prompts should NOT repeat the skill description verbatim; they should be natural user requests
- Each prompt should represent a genuinely different use case for the skill
- Assertions should be specific, objectively verifiable, and test different dimensions:
  - Structural (format, sections present, file created)
  - Content (key information included, correct data)
  - Correctness (no errors, valid output)
  - Completeness (all required parts addressed)
  - Quality (follows best practices mentioned in the skill)
- Assertions should NOT all pass or fail together — test independent aspects

Respond with ONLY a JSON array inside <eval_cases> tags — no other text:

<eval_cases>
[
  {{
    "eval_id": 0,
    "eval_name": "short-kebab-case-name",
    "prompt": "The realistic user prompt",
    "assertions": [
      "The output includes X",
      "The response addresses Y",
      "The format follows Z"
    ]
  }}
]
</eval_cases>

Every item must have "eval_id" (int starting at 0), "eval_name" (short kebab-case), "prompt" (string), and "assertions" (array of strings with 5-8 items).
"""


def _parse_generated_cases(response_text: str) -> list[dict]:
    """Parse eval cases from model response and validate."""
    data = parse_tagged_json(response_text, "eval_cases")

    validated: list[dict] = []
    for i, item in enumerate(data):
        if not isinstance(item, dict):
            raise ValueError(f"Item {i} is not a dict: {item!r}")
        if "prompt" not in item or not isinstance(item["prompt"], str):
            raise ValueError(f"Item {i} missing 'prompt' string: {item!r}")
        assertions = item.get("assertions", item.get("expectations", []))
        if not isinstance(assertions, list) or len(assertions) < 1:
            raise ValueError(f"Item {i} has no assertions: {item!r}")
        if len(assertions) < 5:
            print(
                f"Warning: eval case {i} has only {len(assertions)} assertions (expected 5-8)",
                flush=True,
                file=sys.stderr,
            )

        validated.append({
            "eval_id": item.get("eval_id", i),
            "eval_name": item.get("eval_name", f"eval-{i}"),
            "prompt": item["prompt"],
            "assertions": [str(a) for a in assertions],
        })

    return validated


def _generate_and_save(
    skill_path: Path,
    workspace: Path,
    iter_dir: Path,
    evals_path: "Path | None",
    count: int,
    model: "str | None",
    progress: "object | None",
) -> list[dict]:
    """Generate eval cases via SDK and save them to disk.

    The generated file is written to iter_dir/skill-evals.json so each
    iteration keeps its own eval set.  evals_path overrides this if provided.
    """
    output_path = evals_path or (iter_dir / "skill-evals.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    def _on_progress(msg: str) -> None:
        if progress is not None:
            progress.log(msg)  # type: ignore[union-attr]
        else:
            print(msg, flush=True, file=sys.stderr)

    name, description, full_content = parse_skill_md(skill_path)
    if len(full_content) > _SKILL_CONTENT_LIMIT:
        _on_progress(
            f"{_ts()} content_eval: warning — SKILL.md truncated from "
            f"{len(full_content)} to {_SKILL_CONTENT_LIMIT} chars for eval generation"
        )
    prompt = _build_generation_prompt(name, description, full_content, count)

    _on_progress(f"{_ts()} content_eval: generating {count} eval cases via SDK")
    response, usage = run_coro_sync(
        call_copilot_text(
            prompt=prompt,
            model=model,
            timeout_seconds=120,
            on_progress=_on_progress,
        )
    )
    _on_progress(
        f"{_ts()} content_eval: generation done "
        f"({usage['input_tokens']}+{usage['output_tokens']} tokens)"
    )

    cases = _parse_generated_cases(response)
    output_path.write_text(json.dumps(cases, indent=2))
    _on_progress(f"{_ts()} content_eval: wrote {len(cases)} eval cases to {output_path}")
    return cases
