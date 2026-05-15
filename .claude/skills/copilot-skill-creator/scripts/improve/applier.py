"""SKILL.md rewriter for content improve workflow."""

from __future__ import annotations

from pathlib import Path

from scripts.utils import _ts, call_copilot_text, extract_tag, run_coro_sync, strip_markdown_fence


def apply_skill_edits(
    skill_path: Path,
    improvement_text: str,
    model: "str | None",
    on_progress=None,
) -> None:
    """Apply plan to SKILL.md using a constrained model rewrite."""
    skill_file = skill_path / "SKILL.md"
    current = skill_file.read_text()

    backup = skill_path / "SKILL.md.bak"
    if backup.exists():
        idx = 1
        while (skill_path / f"SKILL.md.bak.{idx}").exists():
            idx += 1
        backup = skill_path / f"SKILL.md.bak.{idx}"
    backup.write_text(current)

    # Keep backup growth bounded during repeated improve loops.
    backups = sorted(
        (p for p in skill_path.glob("SKILL.md.bak*") if p.is_file()),
        key=lambda p: p.stat().st_mtime,
    )
    for old_backup in backups[:-3]:
        try:
            old_backup.unlink()
        except OSError:
            pass

    prompt = f"""You are updating a SKILL.md file using an approved improvement plan.

Rules:
- Return the COMPLETE updated SKILL.md
- Preserve YAML frontmatter fields unless required changes are in the plan
- Keep the writing concise and practical
- Do not add placeholder text
- Do not wrap output in code fences

Improvement plan:
<improvement_plan>
{improvement_text}
</improvement_plan>

Current SKILL.md:
<current_skill_md>
{current}
</current_skill_md>

Return only the updated file inside <updated_skill_md> tags.
"""

    response, usage = run_coro_sync(
        call_copilot_text(
            prompt=prompt,
            model=model,
            timeout_seconds=240,
            on_progress=on_progress,
        )
    )
    if on_progress:
        on_progress(
            f"{_ts()} content_improve: apply tokens "
            f"{usage.get('input_tokens', 0)}+{usage.get('output_tokens', 0)}"
        )

    updated = strip_markdown_fence(extract_tag(response, "updated_skill_md"))
    if not updated or "---" not in updated:
        raise ValueError("Model returned invalid SKILL.md content; aborting apply")

    skill_file.write_text(updated)
