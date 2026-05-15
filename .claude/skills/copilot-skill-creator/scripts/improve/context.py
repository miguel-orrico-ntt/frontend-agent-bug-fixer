"""Run context loading for content improve workflow."""

from __future__ import annotations

import json
from pathlib import Path

from scripts.utils import load_json_if_exists, load_text_if_exists


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text())


def _run_id_for_path(base_dir: Path, run_dir: Path) -> str:
    return str(run_dir.relative_to(base_dir)).replace("/", "-").replace("\\", "-")


def _build_run_map(iter_dir: Path) -> dict[str, Path]:
    """Build run_id -> run_dir using the same encoding as eval-viewer."""
    run_map: dict[str, Path] = {}
    for eval_dir in sorted(iter_dir.glob("eval-*")):
        if not eval_dir.is_dir():
            continue
        for cfg_dir in sorted(eval_dir.iterdir()):
            if not cfg_dir.is_dir():
                continue
            if cfg_dir.name.startswith("."):
                continue

            run_dirs = sorted(
                d for d in cfg_dir.iterdir() if d.is_dir() and d.name.startswith("run-")
            )
            if run_dirs:
                for run_dir in run_dirs:
                    run_map[_run_id_for_path(iter_dir, run_dir)] = run_dir
            else:
                run_map[_run_id_for_path(iter_dir, cfg_dir)] = cfg_dir
    return run_map


def load_run_context(iter_dir: Path, reviews: list[dict]) -> list[dict]:
    """Load transcript/grading/metadata context for feedback-marked runs."""
    run_map = _build_run_map(iter_dir)
    contexts: list[dict] = []

    for review in reviews:
        run_id = str(review.get("run_id", "")).strip()
        feedback = str(review.get("feedback", "")).strip()
        if not run_id or not feedback:
            continue

        run_dir = run_map.get(run_id)
        if run_dir is None:
            contexts.append({
                "run_id": run_id,
                "feedback": feedback,
                "missing": True,
            })
            continue

        transcript = load_text_if_exists(run_dir / "outputs" / "transcript.md")
        if not transcript:
            transcript = load_text_if_exists(run_dir / "transcript.md")

        grading = load_json_if_exists(run_dir / "grading.json")
        metadata = {}
        for candidate in (
            run_dir / "eval_metadata.json",
            run_dir.parent / "eval_metadata.json",
            run_dir.parent.parent / "eval_metadata.json",
        ):
            metadata = load_json_if_exists(candidate)
            if metadata:
                break

        contexts.append({
            "run_id": run_id,
            "feedback": feedback,
            "run_dir": str(run_dir),
            "metadata": metadata,
            "grading": grading,
            "transcript": transcript,
            "missing": False,
        })

    return contexts
