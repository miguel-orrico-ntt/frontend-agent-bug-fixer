#!/usr/bin/env python3
"""Optimize skill description from a prepared eval set (stage 2 of desc workflow).

This stage is fully self-contained:
- Runs trigger evals with Copilot SDK
- Iteratively proposes improved descriptions
- Picks the best result and optionally applies it to SKILL.md
"""

from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from pathlib import Path
from typing import Callable

from scripts.desc.improver import _MAX_DESCRIPTION_CHARS, improve_description, improve_description_async
from scripts.desc.loop import _run_loop_async, run_loop
from scripts.desc.runner import _run_eval_async, run_eval, run_single_query_async
from scripts.desc.skill_io import (
    _apply_description_to_content,
    _read_skill_md,
    apply_description,
    find_project_root,
)
from scripts.desc.splitting import load_eval_set, validate_eval_set
from scripts.desc_report import generate_html
from scripts.tui import EvalProgress
from scripts.utils import _ts, parse_skill_md


ProgressCallback = Callable[[str], None]

_DESC_OPTIMIZE_STAGES = [
    "Optimize description",
    "Apply",
    "Report",
]


def run_desc_optimize(
    skill_path: Path,
    model: str,
    eval_set: list[dict] | None = None,
    eval_set_path: Path | None = None,
    max_iterations: int = 5,
    no_apply: bool = False,
    num_workers: int = 4,
    runs_per_query: int = 3,
    timeout: int = 45,
    holdout: float = 0.4,
    plateau_patience: int = 2,
    verbose: bool = False,
    use_tui: bool = True,
) -> dict:
    """Run description optimization loop and optionally apply best description."""
    if eval_set is None:
        if not eval_set_path:
            raise ValueError("Either eval_set or eval_set_path must be provided")
        eval_set = load_eval_set(eval_set_path)
    else:
        validate_eval_set(eval_set)

    name, original_description, _ = parse_skill_md(skill_path)
    progress = EvalProgress(
        cases=[],
        configs=[],
        num_runs=1,
        skill_name=name,
        iteration=1,
        title="desc_optimize",
        stages=_DESC_OPTIMIZE_STAGES,
        model=model,
        enabled=use_tui,
    )

    def _log(msg: str) -> None:
        progress.log(msg)

    with progress:
        progress.set_matrix_visible(False)

        progress.set_stage(
            "Optimize description",
            "running",
            f"{_ts()} desc_optimize: running loop ({len(eval_set)} queries)",
        )
        progress.set_stage_progress(0, max_iterations)
        progress.set_stage_detail(
            f"Running optimization loop with {len(eval_set)} queries ({max_iterations} iterations)…"
        )
        _run_interrupted = False
        try:
            results = run_loop(
                eval_set=eval_set,
                skill_path=skill_path,
                description_override=None,
                num_workers=num_workers,
                timeout=timeout,
                max_iterations=max_iterations,
                runs_per_query=runs_per_query,
                trigger_threshold=0.5,
                holdout=holdout,
                plateau_patience=plateau_patience,
                model=model,
                verbose=False,
                on_progress=_log,
                progress=progress,
            )
            progress.set_stage("Optimize description", "done", f"{_ts()} desc_optimize: optimization complete")
        except KeyboardInterrupt:
            _run_interrupted = True
            progress.set_stage(
                "Optimize description", "interrupted",
                f"{_ts()} desc_optimize: interrupted — aggregating completed iterations",
            )
            _log(
                f"{_ts()} desc_optimize: interrupted. Completed iterations are checkpointed. "
                "Re-run the same command to resume."
            )
            # Fall through to Apply/Report with whatever partial results the
            # loop wrote to the checkpoint.  If none exist, return early.
            _ckpt = skill_path / "eval-workspace" / "desc" / "loop-checkpoint.json"
            if not _ckpt.exists():
                return {}
            try:
                _c = json.loads(_ckpt.read_text())
                _history = _c.get("history", [])
            except (ValueError, OSError):
                _history = []
            if not _history:
                return {}
            _best = max(_history, key=lambda h: (h["train_passed"], -h["iteration"]))
            results = {
                "exit_reason": "interrupted",
                "original_description": original_description,
                "best_description": _best["description"],
                "best_score": f"{_best['train_passed']}/{_best['train_total']}",
                "best_train_score": f"{_best['train_passed']}/{_best['train_total']}",
                "best_test_score": None,
                "final_description": _c.get("current_description", _best["description"]),
                "iterations_run": len(_history),
                "holdout": holdout,
                "train_size": _best["train_total"],
                "test_size": 0,
                "history": _history,
            }

        best_description = results.get("best_description", "")
        if not no_apply and best_description:
            progress.set_stage("Apply", "running", f"{_ts()} desc_optimize: applying best description")
            progress.set_stage_progress(0, 1)
            progress.set_stage_detail("Writing optimized description to SKILL.md…")
            try:
                apply_description(skill_path, best_description)
                results["applied_description"] = best_description
                progress.set_stage_progress(1, 1)
                progress.set_stage("Apply", "done", f"{_ts()} desc_optimize: description applied")
            except (ValueError, FileNotFoundError) as exc:
                progress.set_stage("Apply", "failed", f"{_ts()} desc_optimize: apply failed ({exc})")
        else:
            progress.set_stage("Apply", "skipped", f"{_ts()} desc_optimize: apply skipped")

        score = results.get("best_score", "N/A")
        progress.set_stage("Report", "running", f"{_ts()} desc_optimize: writing summary")
        progress.set_stage_progress(0, 1)
        progress.set_stage_detail(f"Best score: {score}")
        _log(f"{_ts()} desc_optimize: done — best score {score}")
        _log("--- Description comparison ---")
        _log(f"Before: {original_description}")
        _log(f"After:  {best_description}")
        _log(f"Score:  {score}")

        report_dir = skill_path / "eval-workspace" / "desc"
        report_dir.mkdir(parents=True, exist_ok=True)
        report_path = report_dir / "report.html"
        html = generate_html(results, auto_refresh=False, skill_name=name)
        report_path.write_text(html)
        _log(f"{_ts()} desc_optimize: report {report_path.resolve().as_uri()}")
        try:
            import threading
            threading.Thread(
                target=webbrowser.open,
                args=(report_path.resolve().as_uri(),),
                daemon=True,
            ).start()
        except Exception:
            pass

        progress.set_stage_progress(1, 1)
        progress.set_stage("Report", "done", f"{_ts()} desc_optimize: summary complete")

    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Optimize description from eval set")
    parser.add_argument("--skill-path", required=True, type=Path, help="Path to skill directory containing SKILL.md")
    parser.add_argument("--model", required=True, help="Copilot model to use")
    parser.add_argument("--eval-set", required=True, type=Path, help="Path to eval_set.json")
    parser.add_argument("--max-iterations", type=int, default=5, help="Max optimization iterations")
    parser.add_argument("--no-apply", action="store_true", help="Do not write best description to SKILL.md")
    parser.add_argument("--num-workers", type=int, default=2, help="Max concurrent eval queries (default: 2)")
    parser.add_argument("--timeout", type=int, default=45, help="Per-query timeout in seconds (default: 45)")
    parser.add_argument("--verbose", action="store_true", help="Verbose progress")
    parser.add_argument("--no-tui", action="store_true", help="Disable rich TUI")
    args = parser.parse_args()

    try:
        results = run_desc_optimize(
            skill_path=args.skill_path,
            model=args.model,
            eval_set_path=args.eval_set,
            max_iterations=args.max_iterations,
            no_apply=args.no_apply,
            num_workers=args.num_workers,
            timeout=args.timeout,
            verbose=args.verbose,
            use_tui=not args.no_tui,
        )
    except KeyboardInterrupt:
        print(
            "\nInterrupted. Completed iterations are checkpointed. "
            "Re-run the same command to resume.",
            file=sys.stderr,
        )
        sys.exit(1)

    results_path = args.skill_path / "eval-workspace" / "desc" / "optimize-results.json"
    results_path.parent.mkdir(parents=True, exist_ok=True)
    results_path.write_text(json.dumps(results, indent=2))
    print(json.dumps(results, indent=2))
    print(f"{_ts()} DONE best_score={results.get('best_score', 'N/A')} results={results_path}", file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
