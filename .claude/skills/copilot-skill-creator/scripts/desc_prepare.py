#!/usr/bin/env python3
"""Prepare description-eval set (stage 1 of desc workflow).

This script either loads an existing eval set or generates one, then optionally
runs a human review step in the browser.
"""

from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from pathlib import Path

from scripts.desc.splitting import load_eval_set
from scripts.desc_report import generate_eval_review_html
from scripts.tui import EvalProgress
from scripts.utils import _ts, call_copilot_text, parse_skill_md, parse_tagged_json, run_coro_sync


_DESC_PREPARE_STAGES = [
    "Generate eval set",
    "Review eval set",
]

_DEFAULT_HOLDOUT = 0.4
_SKILL_CONTENT_LIMIT = 4000


def _build_generation_prompt(skill_name: str, skill_description: str, skill_content: str, count: int) -> str:
    """Build the prompt that asks the model to generate a query eval set."""
    skill_excerpt = skill_content[:_SKILL_CONTENT_LIMIT]
    half = max(1, count // 2)
    should_count = count - half
    should_not_count = half

    return f"""You are helping evaluate whether an AI coding assistant correctly identifies when to use a skill called "{skill_name}".

The skill's current description is:
{skill_description}

The skill's full content (for context):
---
{skill_excerpt}
---

Generate a diverse evaluation set of {count} user queries:
- {should_count} queries that SHOULD trigger this skill (the user clearly needs it)
- {should_not_count} queries that should NOT trigger this skill (unrelated topics, similar but different skills, etc.)

Vary the phrasing, vocabulary, and context. Avoid repeating the exact description words.
Include edge cases and ambiguous phrasing to make the eval robust.

Respond with ONLY a JSON array inside <eval_set> tags — no other text:

<eval_set>
[
  {{"query": "...", "should_trigger": true}},
  {{"query": "...", "should_trigger": false}}
]
</eval_set>

Every item must have exactly "query" (string) and "should_trigger" (boolean).
"""


def _parse_eval_set(response_text: str) -> list[dict]:
    """Parse <eval_set> tags from response and validate the array."""
    data = parse_tagged_json(response_text, "eval_set")

    validated: list[dict] = []
    for idx, item in enumerate(data):
        if not isinstance(item, dict):
            raise ValueError(f"Item {idx} is not a dict: {item!r}")
        if "query" not in item or not isinstance(item["query"], str):
            raise ValueError(f"Item {idx} missing 'query' string: {item!r}")
        if "should_trigger" not in item or not isinstance(item["should_trigger"], bool):
            raise ValueError(f"Item {idx} missing 'should_trigger' bool: {item!r}")
        validated.append({"query": item["query"], "should_trigger": item["should_trigger"]})

    return validated


def generate_eval_queries(
    skill_path: Path,
    count: int = 20,
    model: str | None = None,
    timeout: int = 120,
    on_progress=None,
) -> list[dict]:
    """Generate a description-eval query set for the given skill."""
    name, description, full_content = parse_skill_md(skill_path)
    if len(full_content) > _SKILL_CONTENT_LIMIT and on_progress:
        on_progress(
            f"{_ts()} desc_prepare: warning — SKILL.md truncated from "
            f"{len(full_content)} to {_SKILL_CONTENT_LIMIT} chars for query generation"
        )
    prompt = _build_generation_prompt(name, description, full_content, count)
    response, usage = run_coro_sync(
        call_copilot_text(
            prompt=prompt,
            model=model,
            timeout_seconds=timeout,
            on_progress=on_progress,
        )
    )
    if on_progress:
        on_progress(
            f"{_ts()} desc_prepare: generation usage ({usage['input_tokens']}+{usage['output_tokens']} tokens)"
        )
    return _parse_eval_set(response)


def run_desc_prepare(
    skill_path: Path,
    model: str,
    count: int = 20,
    eval_set_path: Path | None = None,
    skip_review: bool = False,
    verbose: bool = False,
    use_tui: bool = True,
) -> list[dict]:
    """Acquire and optionally review eval set for description optimization."""
    name, original_description, _ = parse_skill_md(skill_path)

    # Resume: if no explicit path was given, check for an existing eval-set.json
    # written by a previous run.  Load it instead of regenerating.
    _default_output = skill_path / "eval-workspace" / "desc" / "eval-set.json"
    if eval_set_path is None and _default_output.exists():
        eval_set_path = _default_output

    progress = EvalProgress(
        cases=[],
        configs=[],
        num_runs=1,
        skill_name=name,
        iteration=1,
        title="desc_prepare",
        stages=_DESC_PREPARE_STAGES,
        model=model,
        enabled=use_tui,
    )

    def _log(msg: str) -> None:
        progress.log(msg)

    with progress:
        progress.set_matrix_visible(False)

        progress.set_stage("Generate eval set", "running", f"{_ts()} desc_prepare: acquiring eval set")
        progress.set_stage_progress(0, 2)
        progress.set_stage_detail("Generating trigger/non-trigger queries for the skill…")
        if eval_set_path and eval_set_path.exists():
            _log(f"{_ts()} desc_prepare: loading eval set from {eval_set_path}")
            progress.set_stage_progress(1, 2)
            eval_set = load_eval_set(eval_set_path)
        else:
            _log(f"{_ts()} desc_prepare: generating {count} queries")
            progress.set_stage_detail(f"LLM generating {count} trigger/non-trigger queries…")
            eval_set = generate_eval_queries(
                skill_path,
                count=count,
                model=model,
                on_progress=_log,
            )
            progress.set_stage_progress(1, 2)
            _log(f"{_ts()} desc_prepare: generated {len(eval_set)} queries")
        progress.set_stage_progress(2, 2)
        progress.set_stage("Generate eval set", "done", f"{_ts()} desc_prepare: eval set ready")

        # Show generated queries in the matrix
        query_cases = [
            {"eval_id": str(i), "prompt": item.get("query", "")[:80]}
            for i, item in enumerate(eval_set)
        ]
        progress.set_cases(query_cases, ["should_trigger"], 1)
        progress.set_matrix_visible(True)
        for i, item in enumerate(eval_set):
            status = "done" if item.get("should_trigger") else "failed"
            progress.update(str(i), "should_trigger", 1, status)

        if not skip_review and not (eval_set_path and eval_set_path.exists()):
            progress.set_stage("Review eval set", "running", f"{_ts()} desc_prepare: creating review page")
            progress.set_stage_progress(0, 3)
            progress.set_stage_detail("Generating review page…")
            html = generate_eval_review_html(eval_set, skill_name=name)
            review_dir = skill_path / "eval-workspace" / "desc"
            review_dir.mkdir(parents=True, exist_ok=True)
            review_path = review_dir / "review.html"
            review_path.write_text(html)

            _log(f"{_ts()} desc_prepare: review page {review_path.resolve().as_uri()}")
            try:
                import threading
                threading.Thread(
                    target=webbrowser.open,
                    args=(review_path.resolve().as_uri(),),
                    daemon=True,
                ).start()
            except Exception:
                pass

            default_download = Path("~/Downloads/eval_set.json").expanduser()
            progress.set_stage_progress(1, 3)
            progress.set_stage("Review eval set", "waiting", "Waiting for eval_set.json path via stdin")
            progress.set_stage_detail("Review the page, then provide eval_set.json path…")
            stdin_is_interactive = sys.stdin.isatty()
            if not stdin_is_interactive:
                _log(f"{_ts()} desc_prepare: stdin is non-interactive, skipping prompt input")
                user_input = ""
            else:
                try:
                    user_input = input().strip()
                except (EOFError, KeyboardInterrupt):
                    user_input = ""

            candidate_path = Path(user_input) if user_input else (default_download if stdin_is_interactive else None)
            if candidate_path and candidate_path.exists():
                _log(f"{_ts()} desc_prepare: loading approved eval set from {candidate_path}")
                eval_set = load_eval_set(candidate_path)
            else:
                _log(f"{_ts()} desc_prepare: approved file not found, using generated set")
            progress.set_stage("Review eval set", "done", f"{_ts()} desc_prepare: review complete")
        else:
            progress.set_stage("Review eval set", "skipped", f"{_ts()} desc_prepare: review skipped")

    return eval_set


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare description eval set")
    parser.add_argument("--skill-path", required=True, type=Path, help="Path to skill directory containing SKILL.md")
    parser.add_argument("--model", required=True, help="Copilot model to use")
    parser.add_argument("--count", type=int, default=20, help="Queries to generate (default: 20)")
    parser.add_argument("--eval-set", type=Path, default=None, help="Existing eval set JSON")
    parser.add_argument("--skip-review", action="store_true", help="Skip browser review")
    parser.add_argument("--verbose", action="store_true", help="Verbose progress")
    parser.add_argument("--no-tui", action="store_true", help="Disable rich TUI")
    args = parser.parse_args()

    eval_set = run_desc_prepare(
        skill_path=args.skill_path,
        model=args.model,
        count=args.count,
        eval_set_path=args.eval_set,
        skip_review=args.skip_review,
        verbose=args.verbose,
        use_tui=not args.no_tui,
    )

    output_path = args.skill_path / "eval-workspace" / "desc" / "eval-set.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(eval_set, indent=2))
    print(f"{_ts()} DONE output={output_path}")


if __name__ == "__main__":
    main()
