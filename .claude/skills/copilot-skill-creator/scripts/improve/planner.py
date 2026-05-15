"""Improvement plan generator for content improve workflow."""

from __future__ import annotations

import json
from pathlib import Path

from scripts.utils import _ts, call_copilot_text, extract_tag, parse_skill_md, run_coro_sync


def _trim(text: str, limit: int = 1200) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + "\n... (truncated)"


def generate_improvement_plan(
    skill_path: Path,
    run_contexts: list[dict],
    benchmark: dict,
    model: "str | None",
    on_progress=None,
) -> str:
    """Generate a concrete improvement plan from user feedback + run artifacts."""
    name, description, skill_md = parse_skill_md(skill_path)
    run_blocks: list[str] = []
    for idx, ctx in enumerate(run_contexts, start=1):
        if ctx.get("missing"):
            run_blocks.append(
                f"[{idx}] run_id={ctx.get('run_id')}\n"
                f"Feedback: {ctx.get('feedback')}\n"
                "Artifacts: missing"
            )
            continue

        md = ctx.get("metadata", {}) or {}
        prompt = str(md.get("prompt", ""))
        grading = ctx.get("grading", {}) or {}
        summary = grading.get("summary", {}) if isinstance(grading, dict) else {}
        pass_rate = summary.get("pass_rate")
        pass_part = f"pass_rate={pass_rate}" if pass_rate is not None else "pass_rate=unknown"

        run_blocks.append(
            f"[{idx}] run_id={ctx.get('run_id')}\n"
            f"Feedback: {ctx.get('feedback')}\n"
            f"Eval prompt: {_trim(prompt, 300)}\n"
            f"Grading summary: {pass_part}\n"
            f"Transcript excerpt:\n{_trim(str(ctx.get('transcript', '')), 900)}"
        )

    prompt = f"""You are improving a skill named \"{name}\".

Current description:
{description}

Current SKILL.md:
<skill_md>
{skill_md}
</skill_md>

Benchmark summary (JSON excerpt):
<benchmark>
{json.dumps(benchmark.get('run_summary', {}), indent=2)[:5000]}
</benchmark>

User feedback and run artifacts:
<feedback_runs>
{chr(10).join(run_blocks)}
</feedback_runs>

Create a practical improvement plan that generalizes beyond these exact evals.
Focus on:
1) Which parts of SKILL.md should change and why
2) How to reduce repeated failure patterns
3) Any instructions that should be removed because they add noise
4) Whether helper scripts/references should be added

Return ONLY markdown inside <improvement_plan> tags.
"""

    response, usage = run_coro_sync(
        call_copilot_text(
            prompt=prompt,
            model=model,
            timeout_seconds=180,
            on_progress=on_progress,
        )
    )
    if on_progress:
        on_progress(
            f"{_ts()} content_improve: plan tokens "
            f"{usage.get('input_tokens', 0)}+{usage.get('output_tokens', 0)}"
        )
    return extract_tag(response, "improvement_plan")
