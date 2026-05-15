"""Shared grading logic for content-eval workflows.

Consolidates output-file reading, grading prompt construction, response
parsing, and the async/sync grade_run entry points previously duplicated
between content_eval.py and content_grade.py.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Callable

from scripts.utils import ProgressCallback, _emit_progress, _ts, call_copilot_text, run_coro_sync


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

TEXT_EXTENSIONS: frozenset[str] = frozenset({
    ".txt", ".md", ".json", ".csv", ".py", ".js", ".ts", ".tsx", ".jsx",
    ".yaml", ".yml", ".xml", ".html", ".css", ".sh", ".sql", ".r", ".toml",
    ".go", ".rs", ".java", ".c", ".cpp", ".h",
})

METADATA_FILES: frozenset[str] = frozenset({"transcript.md", "user_notes.md", "metrics.json"})

DEFAULT_GRADER_PATH = Path(__file__).parent.parent / "agents" / "grader.md"

GRADING_JSON_SCHEMA = """\
{
  "expectations": [
    {"text": "...", "passed": true|false, "evidence": "..."}
  ],
  "summary": {"passed": N, "failed": N, "total": N, "pass_rate": 0.0},
  "claims": [{"claim": "...", "type": "factual|process|quality", "verified": true|false, "evidence": "..."}],
  "user_notes_summary": {"uncertainties": [], "needs_review": [], "workarounds": []},
  "eval_feedback": {"suggestions": [], "overall": "..."}
}"""


# ---------------------------------------------------------------------------
# Output file reading
# ---------------------------------------------------------------------------


def read_output_files(outputs_dir: Path) -> tuple[str, str]:
    """Read text output files and return (transcript_text, outputs_summary)."""
    if not outputs_dir.exists():
        return "", "(outputs directory not found)"

    transcript_path = outputs_dir / "transcript.md"
    transcript_text = ""
    if transcript_path.exists():
        try:
            transcript_text = transcript_path.read_text(errors="replace")
        except OSError:
            transcript_text = "(could not read transcript)"

    parts: list[str] = []
    for file_path in sorted(outputs_dir.iterdir()):
        if not file_path.is_file() or file_path.name in METADATA_FILES:
            continue
        ext = file_path.suffix.lower()
        if ext in TEXT_EXTENSIONS:
            try:
                content = file_path.read_text(errors="replace")
                parts.append(f"### {file_path.name}\n\n```\n{content}\n```")
            except OSError:
                parts.append(f"### {file_path.name}\n\n(read error)")
        else:
            try:
                size = file_path.stat().st_size
                parts.append(f"### {file_path.name}\n\n(binary file, {size:,} bytes, type: {ext})")
            except OSError:
                parts.append(f"### {file_path.name}\n\n(binary file)")

    outputs_summary = "\n\n".join(parts) if parts else "(no output files found)"
    return transcript_text, outputs_summary


# ---------------------------------------------------------------------------
# Grading prompt construction
# ---------------------------------------------------------------------------


def build_grading_prompt(
    expectations: list[str],
    transcript_text: str,
    outputs_summary: str,
    user_notes: str,
    grader_instructions: str,
) -> str:
    """Compose the full grading prompt for one run."""
    exp_list = "\n".join(f"- {item}" for item in expectations) if expectations else "(none)"
    notes_section = f"\n\n## User Notes\n\n{user_notes}" if user_notes.strip() else ""

    return f"""{grader_instructions}

---

## Grading Task

### Expectations to evaluate

{exp_list}

### Execution Transcript

{transcript_text or "(no transcript found)"}

### Output Files

{outputs_summary}{notes_section}

---

Evaluate each expectation against the transcript and output files above.
Also extract implicit claims and provide eval feedback where warranted.

Respond with ONLY a JSON object in `<grading>` tags — no other text:

<grading>
{GRADING_JSON_SCHEMA}
</grading>

The summary.pass_rate must equal summary.passed / summary.total (0.0 when total is 0).
Every expectation in the input list must appear in expectations[] output.
"""


# ---------------------------------------------------------------------------
# Grading response parsing
# ---------------------------------------------------------------------------


def parse_grading(response_text: str, expectations: list[str]) -> dict:
    """Parse <grading> JSON from model response.

    Uses regex for robustness and falls back to a minimal FAIL-all grading
    when parsing fails.
    """
    data: dict | None = None
    match = re.search(r"<grading>\s*(.*?)\s*</grading>", response_text, re.DOTALL)
    if match:
        raw = match.group(1).strip()
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                data = parsed
        except json.JSONDecodeError:
            data = None

    if data is None:
        # Try to find a bare JSON object in the response
        decoder = json.JSONDecoder()
        for idx, ch in enumerate(response_text):
            if ch != "{":
                continue
            try:
                parsed, _ = decoder.raw_decode(response_text[idx:])
                if isinstance(parsed, dict) and "expectations" in parsed:
                    data = parsed
                    break
            except json.JSONDecodeError:
                continue

    if data and isinstance(data, dict) and "expectations" in data:
        exp_list = data.get("expectations", [])
        if isinstance(exp_list, list) and exp_list:
            passed = sum(1 for item in exp_list if item.get("passed"))
            total = len(exp_list)
            data.setdefault("summary", {})
            data["summary"]["passed"] = passed
            data["summary"]["failed"] = total - passed
            data["summary"]["total"] = total
            data["summary"]["pass_rate"] = round(passed / total, 4)
        return data

    fallback_exp = [
        {"text": item, "passed": False, "evidence": "Could not parse grading response"}
        for item in expectations
    ]
    return {
        "expectations": fallback_exp,
        "summary": {
            "passed": 0,
            "failed": len(expectations),
            "total": len(expectations),
            "pass_rate": 0.0,
        },
        "claims": [],
        "user_notes_summary": {"uncertainties": [], "needs_review": [], "workarounds": []},
        "eval_feedback": {
            "suggestions": [],
            "overall": "Grading failed — could not parse model response.",
        },
    }


# ---------------------------------------------------------------------------
# Grade run (async + sync)
# ---------------------------------------------------------------------------


async def grade_run_async(
    expectations: list[str],
    run_dir: Path,
    model: str | None = None,
    grader_path: Path | None = None,
    timeout: int = 180,
    on_progress: ProgressCallback | None = None,
    client: "object | None" = None,
) -> dict:
    """Grade one run asynchronously and write grading.json.

    If *client* is provided it must be started; the caller owns its lifecycle.
    """
    grader_instructions_path = grader_path or DEFAULT_GRADER_PATH
    grader_instructions = ""
    if grader_instructions_path.exists():
        grader_instructions = grader_instructions_path.read_text()

    outputs_dir = run_dir / "outputs"
    transcript_text, outputs_summary = read_output_files(outputs_dir)
    user_notes_path = outputs_dir / "user_notes.md"
    user_notes = user_notes_path.read_text() if user_notes_path.exists() else ""

    prompt = build_grading_prompt(
        expectations, transcript_text, outputs_summary, user_notes, grader_instructions
    )

    t0 = time.monotonic()
    response_text, usage = await call_copilot_text(
        prompt=prompt,
        model=model,
        timeout_seconds=timeout,
        on_progress=on_progress,
        client=client,
    )
    elapsed = time.monotonic() - t0
    _emit_progress(
        on_progress,
        f"{_ts()} grading: done — {round(elapsed, 1)}s "
        f"({usage['input_tokens']}+{usage['output_tokens']} tokens)",
    )

    grading = parse_grading(response_text, expectations)
    overall = str((grading.get("eval_feedback") or {}).get("overall", ""))
    if overall.lower().startswith("grading failed"):
        _emit_progress(
            on_progress,
            f"{_ts()} grading: WARNING - could not parse grading response; "
            "all expectations marked failed",
        )

    timing_path = run_dir / "timing.json"
    if timing_path.exists():
        try:
            timing_data = json.loads(timing_path.read_text())
            grading.setdefault("timing", {})
            grading["timing"]["total_duration_seconds"] = timing_data.get("total_duration_seconds", 0.0)
            grading["timing"]["grader_duration_seconds"] = round(elapsed, 2)
        except (json.JSONDecodeError, OSError):
            pass

    grading_path = run_dir / "grading.json"
    grading_path.write_text(json.dumps(grading, indent=2))
    return grading


def grade_run(
    expectations: list[str],
    run_dir: Path,
    model: str | None = None,
    grader_path: Path | None = None,
    timeout: int = 180,
    on_progress: ProgressCallback | None = None,
) -> dict:
    """Synchronous entry point: grade one run and write grading.json."""
    return run_coro_sync(
        grade_run_async(
            expectations=expectations,
            run_dir=run_dir,
            model=model,
            grader_path=grader_path,
            timeout=timeout,
            on_progress=on_progress,
        )
    )
