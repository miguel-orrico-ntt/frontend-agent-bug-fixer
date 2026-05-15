"""Description improvement via LLM for desc optimize workflow."""

from __future__ import annotations

import re
from typing import Callable

from scripts.utils import _ts, call_copilot_text, run_coro_sync


ProgressCallback = Callable[[str], None]

_MAX_DESCRIPTION_CHARS = 1024


async def improve_description_async(
    skill_name: str,
    skill_content: str,
    current_description: str,
    eval_results: dict,
    history: list[dict],
    model: str,
    train_metrics: "dict | None" = None,
    on_progress: "ProgressCallback | None" = None,
    client: "object | None" = None,
) -> str:
    """Generate improved description from eval outcomes."""
    failed_triggers = [
        item for item in eval_results["results"] if item["should_trigger"] and not item["pass"]
    ]
    false_triggers = [
        item for item in eval_results["results"] if not item["should_trigger"] and not item["pass"]
    ]

    train_score = f"{eval_results['summary']['passed']}/{eval_results['summary']['total']}"

    prompt = f"""You are optimizing a skill description for an AI skill called \"{skill_name}\".

Current description:
<current_description>
\"{current_description}\"
</current_description>

Current train score: {train_score}
"""

    if failed_triggers:
        prompt += "\nFAILED TO TRIGGER (should have triggered but didn't):\n"
        for item in failed_triggers:
            prompt += f'  - "{item["query"]}" (triggered {item["triggers"]}/{item["runs"]} times)\n'

    if false_triggers:
        prompt += "\nFALSE TRIGGERS (triggered but shouldn't have):\n"
        for item in false_triggers:
            prompt += f'  - "{item["query"]}" (triggered {item["triggers"]}/{item["runs"]} times)\n'

    if history:
        prompt += "\nPREVIOUS ATTEMPTS (do NOT repeat these):\n\n"
        for entry in history:
            train_s = f"{entry.get('train_passed', entry.get('passed', 0))}/{entry.get('train_total', entry.get('total', 0))}"
            prompt += f"<attempt train={train_s}>\n"
            prompt += f'Description: "{entry["description"]}"\n'
            prompt += "</attempt>\n\n"

    if train_metrics:
        prompt += (
            "\nCurrent train aggregate metrics: "
            f"precision={train_metrics.get('precision', 0.0):.2f}, "
            f"recall={train_metrics.get('recall', 0.0):.2f}, "
            f"f1={train_metrics.get('f1', 0.0):.2f}, "
            f"accuracy={train_metrics.get('accuracy', 0.0):.2f}\n"
        )

    prompt += f"""

Skill content (for context):
<skill_content>
{skill_content}
</skill_content>

Write a better description that improves triggering while avoiding overfitting.
Keep it under 1024 characters.

Respond with only the new description in <new_description> tags.
"""

    text, _ = await call_copilot_text(
        prompt=prompt,
        model=model,
        timeout_seconds=120,
        on_progress=on_progress,
        client=client,
    )

    match = re.search(r"<new_description>(.*?)</new_description>", text, re.DOTALL)
    description = match.group(1).strip().strip('"') if match else text.strip().strip('"')

    if len(description) > _MAX_DESCRIPTION_CHARS:
        shorten_prompt = (
            f"This skill description is {len(description)} characters, over the 1024-character hard limit:\n\n"
            f'"{description}"\n\n'
            "Rewrite it under 1024 characters while keeping intent coverage. "
            "Respond with only <new_description>...</new_description>."
        )
        shorter_text, _ = await call_copilot_text(
            prompt=shorten_prompt,
            model=model,
            timeout_seconds=120,
            on_progress=on_progress,
            client=client,
        )
        match = re.search(r"<new_description>(.*?)</new_description>", shorter_text, re.DOTALL)
        description = match.group(1).strip().strip('"') if match else shorter_text.strip().strip('"')

    return description


def improve_description(
    skill_name: str,
    skill_content: str,
    current_description: str,
    eval_results: dict,
    history: list[dict],
    model: str,
    train_metrics: "dict | None" = None,
    on_progress: "ProgressCallback | None" = None,
) -> str:
    """Sync wrapper for compatibility with tests/callers."""
    return run_coro_sync(
        improve_description_async(
            skill_name=skill_name,
            skill_content=skill_content,
            current_description=current_description,
            eval_results=eval_results,
            history=history,
            model=model,
            train_metrics=train_metrics,
            on_progress=on_progress,
        )
    )
