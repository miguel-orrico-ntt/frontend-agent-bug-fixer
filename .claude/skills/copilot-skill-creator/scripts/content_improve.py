#!/usr/bin/env python3
"""Run the content-improvement loop from viewer feedback.

This script is stage 2 of the content workflow. It reads feedback from an
existing iteration, proposes and applies SKILL.md improvements, then re-runs
content_eval into iteration-(N+1).

Implementation details live in sub-packages:
  scripts.improve.feedback  — feedback polling and reading
  scripts.improve.context   — run context loading
  scripts.improve.planner   — improvement plan generation
  scripts.improve.applier   — SKILL.md rewriting

Usage:
    python -m scripts.content_improve \
        --skill-path path/to/skill-dir \
        --model claude-sonnet-4.6 \
        [--max-rounds 2] \
        [--no-wait] \
        [--no-viewer]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from scripts.content_eval import _next_iteration, run_content_eval
from scripts.improve.applier import apply_skill_edits
from scripts.improve.context import load_run_context
from scripts.improve.feedback import read_feedback, wait_for_feedback
from scripts.improve.planner import generate_improvement_plan
from scripts.tui import EvalProgress
from scripts.utils import _ts, call_copilot_text, load_json_if_exists, parse_skill_md

# Re-export symbols used by tests
__all__ = [
    "run_content_improve",
    "read_feedback",
    "wait_for_feedback",
]

_CONTENT_IMPROVE_STAGES = [
    "Wait for feedback",
    "Read feedback",
    "Generate plan",
    "Apply edits",
    "Re-evaluate",
]


def run_content_improve(
    skill_path: Path,
    model: str | None = None,
    max_rounds: int = 2,
    num_runs: int | None = None,
    iteration_override: int | None = None,
    no_wait: bool = False,
    no_viewer: bool = False,
    static_path: Path | None = None,
    verbose: bool = False,
    use_tui: bool = True,
) -> dict:
    """Run feedback -> improve -> re-evaluate loop for content workflow.

    Workspace is derived from skill_path/eval-workspace/. The latest existing
    iteration is used as the starting point for improvement.

    num_runs: number of runs per eval case for re-evaluation. If None, auto-detected
    from the previous iteration's benchmark (matching stage 1). Defaults to 1 if
    no previous benchmark is found.
    """
    if max_rounds < 1:
        raise ValueError("max_rounds must be >= 1")

    name, _, _ = parse_skill_md(skill_path)
    workspace = skill_path / "eval-workspace"
    if not workspace.exists():
        raise FileNotFoundError(
            f"No workspace found at {workspace}. Run content_eval first."
        )

    if iteration_override is not None:
        iteration = iteration_override
        if not (workspace / f"iteration-{iteration}" / "benchmark.json").exists():
            raise FileNotFoundError(
                f"iteration-{iteration} does not have a completed benchmark.json in {workspace}."
            )
    else:
        iteration = _next_iteration(workspace) - 1
        if iteration < 1:
            raise FileNotFoundError(
                f"No iteration directories found in {workspace}. Run content_eval first."
            )

        # Walk back to the last *completed* iteration (one that has benchmark.json).
        # An incomplete iteration dir (no benchmark.json) means content_eval was
        # interrupted during re-eval — skip it so we don't improve from bad data.
        while iteration >= 1:
            if (workspace / f"iteration-{iteration}" / "benchmark.json").exists():
                break
            iteration -= 1
        if iteration < 1:
            raise FileNotFoundError(
                f"No completed iteration found in {workspace}. "
                "Run content_eval to completion first."
            )

    progress = EvalProgress(
        cases=[],
        configs=[],
        num_runs=1,
        skill_name=name,
        iteration=iteration,
        title="content_improve",
        stages=_CONTENT_IMPROVE_STAGES,
        model=model,
        enabled=use_tui,
    )

    def _log(msg: str) -> None:
        progress.log(msg)

    rounds: list[dict] = []
    current_iteration = iteration

    if num_runs is not None:
        _reeval_num_runs = num_runs
    else:
        _prev_benchmark = load_json_if_exists(
            workspace / f"iteration-{iteration}" / "benchmark.json"
        )
        _reeval_num_runs = (
            (_prev_benchmark or {}).get("metadata", {}).get("runs_per_configuration", 1)
        )
        if _reeval_num_runs != 1:
            _log(
                f"{_ts()} content_improve: auto-detected num_runs={_reeval_num_runs} "
                f"from iteration-{iteration} benchmark"
            )

    with progress:
        progress.set_matrix_visible(False)

        _rounds_interrupted = False
        try:
            for round_idx in range(1, max_rounds + 1):
                iter_dir = workspace / f"iteration-{current_iteration}"
                if not iter_dir.exists():
                    raise FileNotFoundError(f"Iteration directory not found: {iter_dir}")

                prefetched_reviews: list[dict] | None = None

                _log(
                    f"{_ts()} content_improve: round {round_idx}/{max_rounds} "
                    f"from iteration-{current_iteration}"
                )

                if no_wait:
                    progress.set_stage("Wait for feedback", "skipped", f"{_ts()} content_improve: feedback wait skipped")
                else:
                    progress.set_stage("Wait for feedback", "waiting", f"{_ts()} content_improve: waiting for feedback")
                    progress.set_stage_detail("Waiting for user feedback in eval-viewer…")
                    prefetched_reviews = wait_for_feedback(
                        iter_dir=iter_dir,
                        poll_interval=3,
                        timeout=3600,
                        on_progress=_log,
                    )
                    progress.set_stage_progress(1, 1)
                    progress.set_stage("Wait for feedback", "done", f"{_ts()} content_improve: feedback ready")

                progress.set_stage("Read feedback", "running", f"{_ts()} content_improve: reading feedback")
                progress.set_stage_progress(0, 2)
                progress.set_stage_detail("Loading feedback from eval-viewer…")
                if prefetched_reviews is None:
                    reviews = read_feedback(iter_dir)
                else:
                    reviews = [
                        item for item in prefetched_reviews
                        if isinstance(item, dict) and str(item.get("feedback", "")).strip()
                    ]
                if not reviews:
                    progress.set_stage_progress(1, 2)
                    progress.set_stage(
                        "Read feedback",
                        "done",
                        f"{_ts()} content_improve: no user feedback — proceeding from benchmark analysis",
                    )
                    contexts = []
                else:
                    contexts = load_run_context(iter_dir, reviews)
                    feedback_cases = [
                        {"eval_id": ctx.get("run_id", str(i)), "prompt": ctx.get("feedback", "")[:80]}
                        for i, ctx in enumerate(contexts)
                    ]
                    progress.set_cases(feedback_cases, ["status"], 1)
                    progress.set_matrix_visible(True)
                    for i, ctx in enumerate(contexts):
                        eid = ctx.get("run_id", str(i))
                        status = "done" if not ctx.get("missing") else "failed"
                        progress.update(eid, "status", 1, status)
                    progress.set_stage(
                        "Read feedback",
                        "done",
                        f"{_ts()} content_improve: loaded {len(contexts)} run context(s)",
                    )

                benchmark = load_json_if_exists(iter_dir / "benchmark.json")

                progress.set_matrix_visible(False)
                progress.set_stage("Generate plan", "running", f"{_ts()} content_improve: generating plan")
                progress.set_stage_progress(0, 3)
                progress.set_stage_detail("Building improvement prompt from feedback and benchmark…")

                def _plan_progress(msg: str) -> None:
                    _log(msg)
                    if "sdk: start model call" in msg:
                        progress.set_stage_progress(1, 3)
                        progress.set_stage_detail("Waiting for model to generate improvement plan…")
                    elif "sdk: turn complete" in msg:
                        progress.set_stage_progress(2, 3)
                        progress.set_stage_detail("Extracting improvement plan from response…")

                plan = generate_improvement_plan(
                    skill_path=skill_path,
                    run_contexts=contexts,
                    benchmark=benchmark,
                    model=model,
                    on_progress=_plan_progress,
                )
                progress.set_stage_progress(3, 3)
                progress.set_stage("Generate plan", "done", f"{_ts()} content_improve: plan ready")

                progress.set_stage("Apply edits", "running", f"{_ts()} content_improve: applying SKILL.md changes")
                progress.set_stage_progress(0, 3)
                progress.set_stage_detail("Preparing SKILL.md rewrite prompt…")

                def _apply_progress(msg: str) -> None:
                    _log(msg)
                    if "sdk: start model call" in msg:
                        progress.set_stage_progress(1, 3)
                        progress.set_stage_detail("Waiting for model to rewrite SKILL.md…")
                    elif "sdk: turn complete" in msg:
                        progress.set_stage_progress(2, 3)
                        progress.set_stage_detail("Writing updated SKILL.md to disk…")

                apply_skill_edits(
                    skill_path=skill_path,
                    improvement_text=plan,
                    model=model,
                    on_progress=_apply_progress,
                )
                progress.set_stage_progress(3, 3)
                progress.set_stage("Apply edits", "done", f"{_ts()} content_improve: SKILL.md updated")

                progress.set_stage(
                    "Re-evaluate",
                    "running",
                    f"{_ts()} content_improve: rerunning content_eval",
                )
                progress.set_stage_progress(0, 5)
                progress.set_stage_detail("Running full content_eval pass on updated skill…")

                def _on_cases(cases: list, configs: list, num_runs: int) -> None:
                    progress.set_cases(cases, configs, num_runs)
                    progress.set_matrix_visible(True)

                def _on_update(eval_id: str, config: str, run_idx: int, status: str) -> None:
                    progress.update(eval_id, config, run_idx, status)

                benchmark_new = run_content_eval(
                    skill_path=skill_path,
                    model=model,
                    evals_path=iter_dir / "skill-evals.json" if (iter_dir / "skill-evals.json").exists() else None,
                    num_runs=_reeval_num_runs,
                    num_workers=2,
                    timeout=300,
                    skip_baseline=False,
                    skip_interpret=False,
                    verbose=verbose,
                    use_tui=False,
                    on_log=_log,
                    on_cases=_on_cases,
                    on_update=_on_update,
                    launch_viewer=not no_viewer,
                    static_path=static_path,
                    previous_workspace=iter_dir,
                )
                progress.set_matrix_visible(False)

                next_iteration = current_iteration + 1
                next_dir = workspace / f"iteration-{next_iteration}"
                benchmark_path = next_dir / "benchmark.json"
                report_path_raw = benchmark_new.get("report_path") if isinstance(benchmark_new, dict) else None
                report_path = Path(report_path_raw) if isinstance(report_path_raw, str) else None

                progress.set_stage_progress(5, 5)
                progress.set_stage("Re-evaluate", "done", f"{_ts()} content_improve: iteration-{next_iteration} complete")

                rounds.append({
                    "round": round_idx,
                    "from_iteration": current_iteration,
                    "to_iteration": next_iteration,
                    "feedback_count": len(reviews),
                    "benchmark_path": str(benchmark_path),
                    "run_summary": benchmark_new.get("run_summary", {}),
                    "report_path": str(report_path) if report_path else None,
                })

                current_iteration = next_iteration
                if no_wait:
                    break
        except KeyboardInterrupt:
            _rounds_interrupted = True
            _log(
                f"{_ts()} content_improve: interrupted. "
                "Completed rounds are saved. Re-run to continue from the latest iteration."
            )

    sep = "─" * 52
    first_rate = rounds[0]["run_summary"].get("with_skill", {}).get("pass_rate", {}).get("mean") if rounds else None
    last_rate = rounds[-1]["run_summary"].get("with_skill", {}).get("pass_rate", {}).get("mean") if rounds else None
    last_report = rounds[-1].get("report_path") if rounds else None
    _log(sep)
    _log(f"  ✓  Content improve complete  ({len(rounds)} round{'s' if len(rounds) != 1 else ''})")
    if first_rate is not None and last_rate is not None and len(rounds) > 1:
        _log(f"  Pass rate : {rounds[0]['run_summary'].get('without_skill', {}).get('pass_rate', {}).get('mean', first_rate):.0%} → {last_rate:.0%}  (iteration {iteration} → {current_iteration})")
    elif last_rate is not None:
        _log(f"  Pass rate : {last_rate:.0%}  (iteration {current_iteration})")
    if last_report:
        _log(f"  Report    : {Path(last_report).resolve().as_uri()}")
    _log(f"  Next      : Run description eval to optimize skill triggering.")
    _log(sep)

    return {
        "start_iteration": iteration,
        "last_iteration": current_iteration,
        "rounds_completed": len(rounds),
        "rounds": rounds,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run content improvement loop from viewer feedback")
    parser.add_argument("--skill-path", required=True, type=Path, help="Path to skill directory (eval-workspace derived from skill-path/eval-workspace/)")
    parser.add_argument("--model", default=None, help="Copilot model override")
    parser.add_argument("--max-rounds", type=int, default=2, help="Max improve rounds (default: 2)")
    parser.add_argument("--num-runs", type=int, default=None, help="Runs per eval case for re-evaluation (default: match stage 1)")
    parser.add_argument("--iteration", type=int, default=None, help="Use this specific iteration as base (default: latest completed)")
    parser.add_argument("--no-wait", action="store_true", help="Do not poll; read existing feedback.json immediately")
    parser.add_argument("--no-viewer", action="store_true", help="Do not launch viewer after re-eval")
    parser.add_argument("--static", type=Path, default=None, help="Write static viewer HTML instead of starting server")
    parser.add_argument("--output", type=Path, default=None, help="Write results JSON to this file")
    parser.add_argument("--verbose", action="store_true", help="Verbose progress logging")
    parser.add_argument("--no-tui", action="store_true", help="Disable Rich TUI")
    args = parser.parse_args()

    try:
        result = run_content_improve(
            skill_path=args.skill_path,
            model=args.model,
            max_rounds=args.max_rounds,
            num_runs=args.num_runs,
            iteration_override=args.iteration,
            no_wait=args.no_wait,
            no_viewer=args.no_viewer,
            static_path=args.static,
            verbose=args.verbose,
            use_tui=not args.no_tui,
        )
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        sys.exit(1)

    payload = json.dumps(result, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload)
        if args.no_tui:
            print(f"{_ts()} DONE output={args.output}", flush=True, file=sys.stderr)
    else:
        print(payload)
        if args.no_tui:
            print(f"{_ts()} DONE rounds_completed={result.get('rounds_completed', 0)}", flush=True, file=sys.stderr)


if __name__ == "__main__":
    main()
