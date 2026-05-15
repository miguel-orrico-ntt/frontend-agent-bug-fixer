"""SKILL.md I/O helpers and project root detection for desc optimize workflow."""

from __future__ import annotations

import re
from pathlib import Path


_MAX_DESCRIPTION_CHARS = 1024


def _normalize_description(new_description: str) -> str:
    """Normalize description to a single line safe for YAML values."""
    return " ".join(new_description.replace("\r", "\n").splitlines()).strip()


def _yaml_quote_single_line(value: str) -> str:
    """Quote and escape a single-line YAML string value."""
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def find_project_root() -> Path:
    """Find project root by walking up from cwd until .github is found."""
    current = Path.cwd()
    for parent in [current, *current.parents]:
        if (parent / ".github").is_dir():
            return parent
    return current


def _read_skill_md(skill_path: Path) -> str:
    skill_file = skill_path / "SKILL.md"
    if not skill_file.exists():
        raise FileNotFoundError(f"SKILL.md not found at {skill_file}")
    return skill_file.read_text()


def _apply_description_to_content(content: str, new_description: str) -> str:
    """Replace (or insert) the description field in YAML frontmatter."""
    new_description = _normalize_description(new_description)
    lines = content.splitlines(keepends=True)
    if lines and lines[0].strip() == "---":
        fm_end = None
        for idx in range(1, len(lines)):
            if lines[idx].strip() == "---":
                fm_end = idx
                break

        if fm_end is not None:
            desc_idx = None
            for idx in range(1, fm_end):
                if lines[idx].lstrip().startswith("description:"):
                    desc_idx = idx
                    break

            if desc_idx is not None:
                indent_match = re.match(r"^\s*", lines[desc_idx])
                indent = indent_match.group(0) if indent_match else ""
                value = lines[desc_idx].split(":", 1)[1].strip()
                replace_end = desc_idx + 1
                if value in (">", "|", ">-", "|-"):
                    while replace_end < fm_end:
                        raw = lines[replace_end]
                        if raw.strip() == "":
                            replace_end += 1
                            continue
                        if raw.startswith(indent + "  ") or raw.startswith(indent + "\t"):
                            replace_end += 1
                            continue
                        break
                quoted_description = _yaml_quote_single_line(new_description)
                replacement = [f"{indent}description: {quoted_description}\n"]
                return "".join(lines[:desc_idx] + replacement + lines[replace_end:])

    fm_match = re.match(r"^---\n", content)
    if fm_match:
        quoted_description = _yaml_quote_single_line(new_description)
        return content[:fm_match.end()] + f"description: {quoted_description}\n" + content[fm_match.end():]

    quoted_description = _yaml_quote_single_line(new_description)
    return f"---\ndescription: {quoted_description}\n---\n\n{content}"


def apply_description(skill_path: Path, new_description: str) -> None:
    """Apply new description text to SKILL.md with a max size guard."""
    normalized_description = _normalize_description(new_description)
    if len(normalized_description) > _MAX_DESCRIPTION_CHARS:
        raise ValueError(
            f"Description is {len(normalized_description)} chars; must be <= {_MAX_DESCRIPTION_CHARS}."
        )

    content = _read_skill_md(skill_path)
    updated = _apply_description_to_content(content, normalized_description)
    (skill_path / "SKILL.md").write_text(updated)
