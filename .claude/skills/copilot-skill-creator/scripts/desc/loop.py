"""Optimization loop (eval + improve iterations) for desc optimize workflow."""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Callable

from copilot import CopilotClient

from scripts.desc.improver import _MAX_DESCRIPTION_CHARS, improve_description_async
from scripts.desc.runner import _run_eval_async
from scripts.desc.skill_io import find_project_root
from scripts.desc.splitting import split_eval_set, validate_eval_set
from scripts.utils import _ts, compute_classification_metrics, parse_skill_md, run_coro_sync


ProgressCallback = Callable[[str], None]


def run_loop(
    eval_set: list[dict],
    skill_path: Path,
    description_override: "str | None",
    num_workers: int,
    timeout: int,
    max_iterations: int,
    runs_per_query: int,
    trigger_threshold: float,
    holdout: float,
    split_seed: int = 42,
    plateau_patience: int = 0,
    model: str = "",
    verbose: bool = False,
    on_progress: "ProgressCallback | None" = None,
    progress: "object | None" = None,
) -> dict:
    """Run eval + improve loop and return best description metadata."""
    return run_coro_sync(
        _run_loop_async(
            eval_set=eval_set,
            skill_path=skill_path,
            description_override=description_override,
            num_workers=num_workers,
            timeout=timeout,
            max_iterations=max_iterations,
            runs_per_query=runs_per_query,
            trigger_threshold=trigger_threshold,
            holdout=holdout,
            split_seed=split_seed,
            plateau_patience=plateau_patience,
            model=model,
            verbose=verbose,
            on_progress=on_progress,
            progress=progress,
        )
    )


async def _run_loop_async(
    eval_set: list[dict],
    skill_path: Path,
    description_override: "str | None",
    num_workers: int,
    timeout: int,
    max_iterations: int,
    runs_per_query: int,
    trigger_threshold: float,
    holdout: float,
    split_seed: int = 42,
    plateau_patience: int = 0,
    model: str = "",
    verbose: bool = False,
    on_progress: "ProgressCallback | None" = None,
    progress: "object | None" = None,
) -> dict:
    """Run eval + improve loop and return best description metadata."""
    validate_eval_set(eval_set)
    project_root = find_project_root()
    name, original_description, content = parse_skill_md(skill_path)
    current_description = description_override or original_description

    if holdout > 0:
        train_set, test_set = split_eval_set(eval_set, holdout, seed=split_seed)
    else:
        train_set = [dict(item, _original_index=i) for i, item in enumerate(eval_set)]
        test_set = []

    history = []
    exit_reason = "unknown"
    best_train_score_so_far = -1
    stale_iterations = 0

    # Resume: load checkpoint if a previous run was interrupted
    checkpoint_path = skill_path / "eval-workspace" / "desc" / "loop-checkpoint.json"
    start_iteration = 1
    if checkpoint_path.exists():
        try:
            _ckpt = json.loads(checkpoint_path.read_text())
            history = _ckpt.get("history", [])
            current_description = _ckpt.get("current_description", current_description)
            best_train_score_so_far = _ckpt.get("best_train_score_so_far", -1)
            stale_iterations = _ckpt.get("stale_iterations", 0)
            start_iteration = _ckpt.get("iterations_completed", 0) + 1
            if on_progress:
                on_progress(
                    f"{_ts()} desc_optimize: resuming from checkpoint "
                    f"(completed {start_iteration - 1} iteration(s))"
                )
        except (json.JSONDecodeError, OSError):
            pass  # corrupt checkpoint — start fresh

    def _log(message: str) -> None:
        if on_progress:
            on_progress(message)

    client = CopilotClient()
    await client.start()
    try:
        for iteration in range(start_iteration, max_iterations + 1):
            _log(f"{_ts()} desc_optimize: loop iteration {iteration}/{max_iterations}")
            if progress:
                progress.set_iteration(iteration)  # type: ignore[union-attr]
                progress.set_stage_progress(iteration - 1, max_iterations)  # type: ignore[union-attr]
                progress.set_stage_detail(f"Iteration {iteration}/{max_iterations} — evaluating queries…")  # type: ignore[union-attr]

            all_queries = sorted(
                train_set + test_set,
                key=lambda item: item.get("_original_index", 0),
            )

            if progress:
                for qi, q in enumerate(all_queries):
                    q.setdefault("eval_id", qi)
                progress.set_cases(all_queries, ["trigger"], runs_per_query)  # type: ignore[union-attr]
                progress.set_matrix_visible(True)  # type: ignore[union-attr]

            t0 = time.time()
            all_results = await _run_eval_async(
                client=client,
                eval_set=all_queries,
                skill_name=name,
                description=current_description,
                num_workers=num_workers,
                timeout=timeout,
                project_root=project_root,
                runs_per_query=runs_per_query,
                trigger_threshold=trigger_threshold,
                model=model,
                on_progress=on_progress,
                progress=progress,
            )
            eval_elapsed = time.time() - t0

            train_queries_set = {q["query"] for q in train_set}
            train_result_list = [r for r in all_results["results"] if r["query"] in train_queries_set]
            test_result_list = [r for r in all_results["results"] if r["query"] not in train_queries_set]

            train_passed = sum(1 for r in train_result_list if r["pass"])
            train_total = len(train_result_list)
            train_summary = {"passed": train_passed, "failed": train_total - train_passed, "total": train_total}
            train_results = {"results": train_result_list, "summary": train_summary}

            if test_set:
                test_passed = sum(1 for r in test_result_list if r["pass"])
                test_total = len(test_result_list)
                test_summary = {"passed": test_passed, "failed": test_total - test_passed, "total": test_total}
                test_results = {"results": test_result_list, "summary": test_summary}
            else:
                test_summary = None
                test_results = None

            _log(
                f"{_ts()} desc_optimize: eval done — train {train_summary['passed']}/{train_summary['total']} "
                f"({eval_elapsed:.1f}s)"
            )

            if progress:
                if test_summary:
                    progress.add_score(f"{train_summary['passed']}/{train_summary['total']} (h:{test_summary['passed']}/{test_summary['total']})")  # type: ignore[union-attr]
                else:
                    progress.add_score(f"{train_summary['passed']}/{train_summary['total']}")  # type: ignore[union-attr]

            if progress:
                progress.set_matrix_visible(False)  # type: ignore[union-attr]
                progress.set_stage_detail(f"Iteration {iteration}/{max_iterations} — LLM improving description…")  # type: ignore[union-attr]

            history.append({
                "iteration": iteration,
                "description": current_description,
                "train_passed": train_summary["passed"],
                "train_failed": train_summary["failed"],
                "train_total": train_summary["total"],
                "train_results": train_results["results"],
                "test_passed": test_summary["passed"] if test_summary else None,
                "test_failed": test_summary["failed"] if test_summary else None,
                "test_total": test_summary["total"] if test_summary else None,
                "test_results": test_results["results"] if test_results else None,
                "passed": train_summary["passed"],
                "failed": train_summary["failed"],
                "total": train_summary["total"],
                "results": train_results["results"],
            })

            if train_summary["failed"] == 0:
                exit_reason = f"all_passed (iteration {iteration})"
                checkpoint_path.unlink(missing_ok=True)
                break

            if train_summary["passed"] > best_train_score_so_far:
                best_train_score_so_far = train_summary["passed"]
                stale_iterations = 0
            else:
                stale_iterations += 1
                if plateau_patience > 0 and stale_iterations >= plateau_patience:
                    exit_reason = f"plateau (no train improvement for {plateau_patience} iterations)"
                    checkpoint_path.unlink(missing_ok=True)
                    break

                if plateau_patience > 0:
                    recent_scores = [h["train_passed"] for h in history[-plateau_patience:]]
                    if len(recent_scores) == plateau_patience and len(set(recent_scores)) == 1:
                        exit_reason = f"plateau (flat train score for {plateau_patience} iterations)"
                        checkpoint_path.unlink(missing_ok=True)
                        break

            if iteration == max_iterations:
                exit_reason = f"max_iterations ({max_iterations})"
                checkpoint_path.unlink(missing_ok=True)
                break

            pos = [r for r in train_results["results"] if r["should_trigger"]]
            neg = [r for r in train_results["results"] if not r["should_trigger"]]
            tp = sum(r["triggers"] for r in pos)
            pos_runs = sum(r.get("effective_runs", r["runs"]) for r in pos)
            fn = pos_runs - tp
            fp = sum(r["triggers"] for r in neg)
            neg_runs = sum(r.get("effective_runs", r["runs"]) for r in neg)
            tn = neg_runs - fp
            metrics = compute_classification_metrics(tp, fp, fn, tn)

            blinded_history = [
                {k: v for k, v in item.items() if not k.startswith("test_")}
                for item in history
            ]
            t0 = time.time()
            current_description = await improve_description_async(
                skill_name=name,
                skill_content=content,
                current_description=current_description,
                eval_results=train_results,
                history=blinded_history,
                model=model,
                train_metrics=metrics,
                on_progress=on_progress,
                client=client,
            )
            _log(f"{_ts()} desc_optimize: improved description ({time.time() - t0:.1f}s)")

            # Checkpoint after each completed iteration so a re-run can resume.
            checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
            checkpoint_path.write_text(json.dumps({
                "iterations_completed": iteration,
                "current_description": current_description,
                "history": history,
                "best_train_score_so_far": best_train_score_so_far,
                "stale_iterations": stale_iterations,
            }))
    finally:
        await client.stop()

    if test_set:
        best = max(
            history,
            key=lambda item: ((item["test_passed"] or 0), item["train_passed"], -item["iteration"]),
        )
        best_score = f"{best['test_passed']}/{best['test_total']}"
    else:
        best = max(history, key=lambda item: (item["train_passed"], -item["iteration"]))
        best_score = f"{best['train_passed']}/{best['train_total']}"

    _log(f"{_ts()} desc_optimize: loop done — {exit_reason}, best {best_score} (iteration {best['iteration']})")
    return {
        "exit_reason": exit_reason,
        "original_description": original_description,
        "best_description": best["description"],
        "best_score": best_score,
        "best_train_score": f"{best['train_passed']}/{best['train_total']}",
        "best_test_score": f"{best['test_passed']}/{best['test_total']}" if test_set else None,
        "final_description": current_description,
        "iterations_run": len(history),
        "holdout": holdout,
        "train_size": len(train_set),
        "test_size": len(test_set),
        "history": history,
    }
