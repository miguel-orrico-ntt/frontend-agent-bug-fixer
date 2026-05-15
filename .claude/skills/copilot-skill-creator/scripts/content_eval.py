#!/usr/bin/env python3
"""Orchestrate a complete content-eval pipeline deterministically.

This is the top-level orchestrator. Implementation details live in sub-packages:
  scripts.eval.execution    — sandboxed session handler and test-case runner
  scripts.eval.generation   — eval case generation and parsing
  scripts.eval.aggregation  — result aggregation and benchmark generation
  scripts.eval.metadata     — eval metadata I/O and iteration management
  scripts.eval.viewer       — HTML report generation and browser launch

Usage:
    python -m scripts.content_eval \
        --skill-path path/to/skill-dir \
        [--model      claude-sonnet-4] \
        [--evals      path/to/skill-evals.json] \
        [--num-runs   1] \
        [--num-workers 2] \
        [--timeout    300] \
        [--skip-baseline] \
        [--no-viewer | --static path/to/output.html] \
        [--previous-workspace path/to/prev-workspace] \
        [--verbose]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import sys
from pathlib import Path
from typing import Callable

from copilot import CopilotClient

from scripts.eval.aggregation import _interpret_benchmark, generate_benchmark
from scripts.eval.execution import _run_test_case_async
from scripts.eval.generation import _generate_and_save
from scripts.eval.metadata import (
    _DEFAULT_EVALS_FILENAME,
    _load_eval_cases,
    _next_iteration,
    _write_eval_metadata,
)
from scripts.eval.viewer import _VIEWER_SCRIPT, _launch_viewer
from scripts.grading import grade_run_async as _grade_run_async
from scripts.tui import EvalProgress
from scripts.utils import ProgressCallback, _ts, parse_skill_md, run_coro_sync

# Re-export symbols needed by tests and by content_improve.py
from scripts.eval.generation import _build_generation_prompt, _parse_generated_cases  # noqa: F401

__all__ = [
    # Orchestrator
    "run_content_eval",
    # Re-exports for backward compatibility (tests + content_improve.py)
    "_build_generation_prompt",
    "_launch_viewer",
    "_load_eval_cases",
    "_next_iteration",
    "_parse_generated_cases",
    "_write_eval_metadata",
    # Grading backward-compat wrapper
    "grade_run",
    "run_test_case",
]

_CONTENT_EVAL_STAGES = [
    "Validate",
    "Generate evals",
    "Run & Grade",
    "Aggregate",
    "Analyze",
]


# ---------------------------------------------------------------------------
# Progress helpers
# ---------------------------------------------------------------------------

def _prog_update(
    progress: EvalProgress | None,
    eval_id: str,
    config: str,
    run_idx: int,
    status: str,
    msg: str,
) -> None:
    """Update TUI progress or fall back to plain stderr print."""
    if progress is not None:
        progress.update(eval_id, config, run_idx, status, msg)  # type: ignore[arg-type]
    else:
        print(msg, flush=True, file=sys.stderr)


def _prog_log(progress: EvalProgress | None, msg: str) -> None:
    """Log a message to the TUI or plain stderr."""
    if progress is not None:
        progress.log(msg)
    else:
        print(msg, flush=True, file=sys.stderr)


def _fallback_log(on_log: "ProgressCallback | None", msg: str) -> None:
    """Emit a message via callback or stderr."""
    if on_log is not None:
        on_log(msg)
    else:
        print(msg, flush=True, file=sys.stderr)


# ---------------------------------------------------------------------------
# Backward-compat thin wrappers
# ---------------------------------------------------------------------------

def run_test_case(
    prompt: str,
    run_dir: Path,
    model: str | None = None,
    skill_path: Path | None = None,
    timeout: int = 300,
    on_progress: ProgressCallback | None = None,
) -> dict:
    """Synchronous entry point for running one eval test case."""
    from scripts.eval.execution import run_test_case as _rtc
    return _rtc(prompt=prompt, run_dir=run_dir, model=model, skill_path=skill_path,
                timeout=timeout, on_progress=on_progress)


def grade_run(
    expectations: list[str],
    run_dir: Path,
    model: str | None = None,
    timeout: int = 180,
    on_progress: ProgressCallback | None = None,
) -> dict:
    """Grade one run and write grading.json. Delegates to grading module."""
    from scripts.grading import grade_run as _grade_run_sync
    return _grade_run_sync(
        expectations=expectations,
        run_dir=run_dir,
        model=model,
        timeout=timeout,
        on_progress=on_progress,
    )


# ---------------------------------------------------------------------------
# Core concurrent runner
# ---------------------------------------------------------------------------

async def _run_and_grade_async(
    client: CopilotClient,
    case: dict,
    eval_dir: Path,
    skill_path: Path,
    configs: dict[str, "Path | None"],
    num_runs: int,
    model: "str | None",
    timeout: int,
    grading_timeout: int,
    sem: asyncio.Semaphore,
    verbose: bool,
    progress: "EvalProgress | None" = None,
    on_update: "Callable[[str, str, int, str], None] | None" = None,
) -> None:
    """Run and grade all configs/runs for one eval case concurrently."""
    prompt = case.get("prompt", "")
    assertions = case.get("assertions", case.get("expectations", []))
    eval_id = case.get("eval_id", case.get("id", eval_dir.name))

    tasks: list[asyncio.Task] = []

    _MAX_RETRIES = 2

    async def _run_one(config_name: str, skill_p: "Path | None", run_idx: int) -> None:
        if num_runs > 1:
            run_dir = eval_dir / config_name / f"run-{run_idx}"
        else:
            run_dir = eval_dir / config_name

        config_label = f"{config_name}/run-{run_idx}" if num_runs > 1 else config_name

        for attempt in range(1, _MAX_RETRIES + 2):  # attempts: 1, 2, 3
            async with sem:
                if attempt > 1 and run_dir.exists():
                    shutil.rmtree(run_dir, ignore_errors=True)

                if attempt == 1 and (run_dir / "grading.json").exists():
                    _prog_update(
                        progress, str(eval_id), config_name, run_idx, "skipped",
                        f"{_ts()} content_eval: skip {eval_id}/{config_label}",
                    )
                    if on_update is not None:
                        on_update(str(eval_id), config_name, run_idx, "skipped")
                    return
                if attempt > 1:
                    _prog_update(
                        progress, str(eval_id), config_name, run_idx, "retry",
                        f"{_ts()} content_eval: retry {eval_id}/{config_label} (attempt {attempt})",
                    )
                    if on_update is not None:
                        on_update(str(eval_id), config_name, run_idx, "retry")
                else:
                    _prog_update(
                        progress, str(eval_id), config_name, run_idx, "running",
                        f"{_ts()} content_eval: run {eval_id}/{config_label}",
                    )
                    if on_update is not None:
                        on_update(str(eval_id), config_name, run_idx, "running")
                try:
                    await _run_test_case_async(
                        client=client,
                        prompt=prompt,
                        skill_path=skill_p,
                        run_dir=run_dir,
                        model=model,
                        timeout=timeout,
                        on_progress=progress.log if progress is not None else None,
                    )
                    _prog_update(
                        progress, str(eval_id), config_name, run_idx, "grading",
                        f"{_ts()} content_eval: grade {eval_id}/{config_label}",
                    )
                    if on_update is not None:
                        on_update(str(eval_id), config_name, run_idx, "grading")
                    await _grade_run_async(
                        client=client,
                        expectations=assertions,
                        run_dir=run_dir,
                        model=model,
                        timeout=grading_timeout,
                        on_progress=progress.log if progress is not None else None,
                    )
                    _prog_update(
                        progress, str(eval_id), config_name, run_idx, "done",
                        f"{_ts()} content_eval: done {eval_id}/{config_label}",
                    )
                    if on_update is not None:
                        on_update(str(eval_id), config_name, run_idx, "done")
                    return  # success — exit retry loop
                except Exception as exc:
                    if attempt <= _MAX_RETRIES:
                        _prog_update(
                            progress, str(eval_id), config_name, run_idx, "error",
                            f"{_ts()} content_eval: error {eval_id}/{config_label} "
                            f"(attempt {attempt}, will retry): {type(exc).__name__}: {exc}",
                        )
                        if on_update is not None:
                            on_update(str(eval_id), config_name, run_idx, "error")
                    else:
                        _prog_update(
                            progress, str(eval_id), config_name, run_idx, "failed",
                            f"{_ts()} content_eval: failed {eval_id}/{config_label} "
                            f"after {_MAX_RETRIES + 1} attempts: {type(exc).__name__}: {exc}",
                        )
                        if on_update is not None:
                            on_update(str(eval_id), config_name, run_idx, "failed")

    for config_name, skill_p in configs.items():
        for run_idx in range(1, num_runs + 1):
            tasks.append(asyncio.ensure_future(_run_one(config_name, skill_p, run_idx)))

    results = await asyncio.gather(*tasks, return_exceptions=True)
    for result in results:
        if isinstance(result, (KeyboardInterrupt, SystemExit)):
            raise result
        if isinstance(result, Exception):
            _prog_log(
                progress,
                f"{_ts()} content_eval: task error (skipped): {result}",
            )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def run_content_eval(
    skill_path: Path,
    model: str | None = None,
    evals_path: Path | None = None,
    num_runs: int = 1,
    num_workers: int = 2,
    timeout: int = 300,
    grading_timeout: int = 180,
    skip_baseline: bool = False,
    skip_interpret: bool = False,
    generate: bool = False,
    generate_count: int = 5,
    verbose: bool = False,
    use_tui: bool = True,
    on_log: "ProgressCallback | None" = None,
    on_cases: "Callable[[list[dict], list[str], int], None] | None" = None,
    on_update: "Callable[[str, str, int, str], None] | None" = None,
    launch_viewer: bool = False,
    static_path: Path | None = None,
    previous_workspace: Path | None = None,
) -> dict:
    """Run the full content-eval pipeline and return the benchmark dict.

    Args:
        skill_path: Path to skill directory (must contain SKILL.md).
            The eval workspace is created at skill_path/eval-workspace/.
        model: Copilot model override (None = user default).
        evals_path: Path to skill-evals.json; defaults to iteration-N/skill-evals.json
            (written there by --generate), then falls back to workspace/evals/skill-evals.json.
        num_runs: Number of runs per config per eval (default 1).
        num_workers: Max concurrent sessions (default 2).
        timeout: Per-session timeout in seconds for execution (default 300).
        grading_timeout: Per-run timeout in seconds for grading (default 180).
        skip_baseline: If True, only run with_skill (no baseline).
        skip_interpret: If True, skip the ai_analysis LLM call.
        generate: If True, generate eval cases via SDK (ignores existing file).
        generate_count: Number of eval cases to generate (default 5).
        verbose: Print progress to stderr.
        use_tui: Show a rich TUI progress display (default True; auto-disables if not a TTY).
        launch_viewer: If True, generate/open report.html at end of stage.
        static_path: Optional report output path for static viewer HTML.
        previous_workspace: Optional previous iteration workspace for report comparison.

    Returns:
        benchmark dict (also written to workspace/iteration-N/benchmark.json).
    """
    name, _, _ = parse_skill_md(skill_path)

    workspace = skill_path / "eval-workspace"
    workspace.mkdir(parents=True, exist_ok=True)

    iteration = _next_iteration(workspace)

    # If the previous iteration exists but has no benchmark.json, it was
    # interrupted before finishing — resume it rather than creating a new one.
    _resuming = False
    if iteration > 1:
        prev_iter_dir = workspace / f"iteration-{iteration - 1}"
        if prev_iter_dir.exists() and not (prev_iter_dir / "benchmark.json").exists():
            iteration -= 1
            _resuming = True

    cases: list[dict] = []

    iter_dir = workspace / f"iteration-{iteration}"
    iter_dir.mkdir(parents=True, exist_ok=True)

    configs: dict[str, Path | None] = {"with_skill": skill_path}
    if not skip_baseline:
        configs["without_skill"] = None

    config_names = list(configs.keys())
    progress = EvalProgress(
        cases=cases,
        configs=config_names,
        num_runs=num_runs,
        skill_name=name,
        iteration=iteration,
        title="content_eval",
        stages=_CONTENT_EVAL_STAGES,
        model=model,
        enabled=use_tui,
        on_log=on_log,
    )

    sem = asyncio.Semaphore(num_workers)

    async def _orchestrate() -> None:
        client = CopilotClient()
        await client.start()
        try:
            tasks = []
            for idx, case in enumerate(cases):
                eval_id = case.get("eval_id", case.get("id", idx))
                eval_dir = iter_dir / f"eval-{eval_id}"
                eval_dir.mkdir(parents=True, exist_ok=True)
                _write_eval_metadata(eval_dir, case, eval_id)

                tasks.append(
                    asyncio.ensure_future(
                        _run_and_grade_async(
                            client=client,
                            case=case,
                            eval_dir=eval_dir,
                            skill_path=skill_path,
                            configs=configs,
                            num_runs=num_runs,
                            model=model,
                            timeout=timeout,
                            grading_timeout=grading_timeout,
                            sem=sem,
                            verbose=verbose,
                            progress=progress,
                            on_update=on_update,
                        )
                    )
                )
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for r in results:
                if isinstance(r, (KeyboardInterrupt, SystemExit)):
                    raise r
                if isinstance(r, BaseException):
                    _prog_log(
                        progress,
                        f"{_ts()} content_eval: eval task failed (skipped): {type(r).__name__}: {r}",
                    )
            if verbose:
                _prog_log(progress, f"{_ts()} content_eval: all cases complete")
        finally:
            await client.stop()

    benchmark: dict = {}
    benchmark_path = iter_dir / "benchmark.json"

    with progress:
        progress.set_stage("Validate", "running", f"{_ts()} content_eval: validating inputs")
        progress.set_stage_progress(0, 1)
        progress.set_stage_detail("Checking skill path and configuration…")
        progress.set_stage_progress(1, 1)
        progress.set_stage("Validate", "done", f"{_ts()} content_eval: validation complete")

        if _resuming:
            progress.log(
                f"{_ts()} content_eval: resuming incomplete iteration-{iteration} "
                "(already-finished cases will be skipped automatically)"
            )

        if generate and not _resuming:
            progress.set_stage("Generate evals", "running", f"{_ts()} content_eval: generating {generate_count} eval cases")
            progress.set_stage_progress(0, 2)
            progress.set_stage_detail(f"Generating {generate_count} eval cases with {model or 'default model'}…")
            cases = _generate_and_save(skill_path, workspace, iter_dir, evals_path, generate_count, model, progress)
            progress.set_stage_progress(2, 2)
            progress.set_stage("Generate evals", "done", f"{_ts()} content_eval: generated {len(cases)} eval cases")
        else:
            progress.set_stage("Generate evals", "running", f"{_ts()} content_eval: loading eval cases")
            progress.set_stage_progress(0, 1)
            progress.set_stage_detail("Loading eval cases from disk…")
            cases = _load_eval_cases(workspace, evals_path, iter_dir)
            progress.set_stage_progress(1, 1)
            progress.set_stage("Generate evals", "done", f"{_ts()} content_eval: loaded {len(cases)} eval cases")

        progress.set_cases(cases, config_names, num_runs)
        if on_cases is not None:
            on_cases(cases, config_names, num_runs)

        if verbose:
            configs_desc = " + ".join(config_names)
            progress.log(
                f"{_ts()} content_eval: {name}, {len(cases)} case(s), "
                f"{num_runs} run(s), configs=[{configs_desc}], "
                f"workers={num_workers}, timeout={timeout}s"
            )

        progress.set_stage("Run & Grade", "running", f"{_ts()} content_eval: running eval cases")
        progress.set_matrix_visible(True)
        _run_interrupted = False
        try:
            run_coro_sync(_orchestrate())
            progress.set_stage("Run & Grade", "done", f"{_ts()} content_eval: run/grade complete")
        except KeyboardInterrupt:
            _run_interrupted = True
            progress.set_stage(
                "Run & Grade", "interrupted",
                f"{_ts()} content_eval: interrupted – aggregating partial results",
            )
            progress.log(
                f"{_ts()} content_eval: run interrupted (e.g. hibernation or Ctrl-C). "
                "Completed cases are saved to disk. Re-run the same command to resume — "
                "already-finished cases will be skipped automatically."
            )

        progress.set_stage("Aggregate", "running", f"{_ts()} content_eval: aggregating benchmark")
        progress.set_matrix_visible(False)
        progress.set_stage_progress(0, 3)
        progress.set_stage_detail("Loading run results…")
        benchmark = generate_benchmark(
            benchmark_dir=iter_dir,
            skill_name=name,
            skill_path=str(skill_path),
            executor_model=model or "",
            runs_override=num_runs if num_runs > 1 else None,
            primary_config="with_skill",
            baseline_config="without_skill" if not skip_baseline else None,
        )
        progress.set_stage_progress(2, 3)
        progress.set_stage_detail("Writing benchmark.json…")
        benchmark_path.write_text(json.dumps(benchmark, indent=2))
        progress.set_stage_progress(3, 3)
        progress.set_stage("Aggregate", "done", f"{_ts()} content_eval: benchmark written")

        if not skip_interpret:
            progress.set_stage("Analyze", "running", f"{_ts()} content_eval: interpreting benchmark")
            progress.set_stage_progress(0, 2)
            progress.set_stage_detail("LLM is analyzing benchmark results…")
            try:
                interpretation = run_coro_sync(
                    _interpret_benchmark(benchmark_path, model, on_progress=progress.log)
                )
                progress.set_stage_progress(1, 2)
                progress.set_stage_detail("Writing interpretation…")
                if interpretation:
                    benchmark["interpretation"] = interpretation
                    benchmark_path.write_text(json.dumps(benchmark, indent=2))
                progress.set_stage_progress(2, 2)
                progress.set_stage("Analyze", "done", f"{_ts()} content_eval: interpretation complete")
            except Exception as exc:
                progress.set_stage("Analyze", "failed", f"{_ts()} content_eval: interpretation failed ({exc})")
        else:
            progress.set_stage("Analyze", "skipped", f"{_ts()} content_eval: interpretation skipped")

    report_path: Path | None = None
    if launch_viewer:
        report_path = _launch_viewer(
            iter_dir=iter_dir,
            skill_name=name,
            benchmark_path=benchmark_path,
            previous_workspace=previous_workspace,
            static_path=static_path,
            verbose=verbose,
            on_log=on_log,
            skill_path=skill_path,
        )
    elif verbose:
        _fallback_log(on_log, f"Skipped viewer. Benchmark at: {benchmark_path}")

    result = dict(benchmark)
    result["report_path"] = str(report_path) if report_path else None
    return result


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the full content-eval pipeline deterministically"
    )
    parser.add_argument(
        "--skill-path", required=True, type=Path,
        help="Path to skill directory (must contain SKILL.md). Eval workspace created at skill-path/eval-workspace/",
    )
    parser.add_argument(
        "--model", default=None,
        help="Copilot model override (default: user's configured model)",
    )
    parser.add_argument(
        "--evals", type=Path, default=None,
        help="Path to skill-evals.json (default: iteration-N/skill-evals.json, then workspace/evals/skill-evals.json)",
    )
    parser.add_argument(
        "--num-runs", type=int, default=1,
        help="Number of runs per config per eval (default: 1)",
    )
    parser.add_argument(
        "--num-workers", type=int, default=2,
        help="Max concurrent Copilot sessions (default: 2)",
    )
    parser.add_argument(
        "--timeout", type=int, default=300,
        help="Per-session timeout in seconds (default: 300)",
    )
    parser.add_argument(
        "--grading-timeout", type=int, default=180,
        help="Per-run grading timeout in seconds (default: 180)",
    )
    parser.add_argument(
        "--skip-baseline", action="store_true",
        help="Only run with_skill; skip without_skill baseline",
    )
    parser.add_argument(
        "--no-interpret", action="store_true",
        help="Skip the LLM interpretation step (faster; no 'interpretation' key in benchmark.json)",
    )
    parser.add_argument(
        "--generate", action="store_true",
        help="Generate eval cases from the skill via SDK instead of loading from file",
    )
    parser.add_argument(
        "--count", type=int, default=5,
        help="Number of eval cases to generate when using --generate (default: 5)",
    )
    parser.add_argument(
        "--no-viewer", action="store_true",
        help="Skip launching the eval viewer",
    )
    parser.add_argument(
        "--no-tui", action="store_true",
        help="Disable the rich TUI; fall back to plain scrolling log output",
    )
    parser.add_argument(
        "--static", type=Path, default=None,
        help="Write standalone viewer HTML to this path instead of starting a server",
    )
    parser.add_argument(
        "--previous-workspace", type=Path, default=None,
        help="Previous iteration workspace path (shows prior outputs + feedback in viewer)",
    )
    parser.add_argument(
        "--verbose", action="store_true",
        help="Print progress to stderr",
    )
    args = parser.parse_args()

    if not (args.skill_path / "SKILL.md").exists():
        print(f"Error: No SKILL.md found at {args.skill_path}", file=sys.stderr)
        sys.exit(1)

    benchmark = run_content_eval(
        skill_path=args.skill_path,
        model=args.model,
        evals_path=args.evals,
        num_runs=args.num_runs,
        num_workers=args.num_workers,
        timeout=args.timeout,
        grading_timeout=args.grading_timeout,
        skip_baseline=args.skip_baseline,
        skip_interpret=args.no_interpret,
        generate=args.generate,
        generate_count=args.count,
        verbose=args.verbose,
        use_tui=not args.no_tui,
        launch_viewer=not args.no_viewer,
        static_path=args.static,
        previous_workspace=args.previous_workspace,
    )

    name, _, _ = parse_skill_md(args.skill_path)
    workspace = args.skill_path / "eval-workspace"
    iteration = _next_iteration(workspace) - 1
    iter_dir = workspace / f"iteration-{iteration}"
    benchmark_path = iter_dir / "benchmark.json"

    report_path_raw = benchmark.get("report_path") if isinstance(benchmark, dict) else None
    report_path = Path(report_path_raw) if isinstance(report_path_raw, str) else None

    run_summary = benchmark.get("run_summary", {}) if isinstance(benchmark, dict) else {}
    with_rate = run_summary.get("with_skill", {}).get("pass_rate", {}).get("mean")
    without_rate = run_summary.get("without_skill", {}).get("pass_rate", {}).get("mean")
    sep = "─" * 52
    print(f"\n{sep}", file=sys.stderr)
    print(f"  ✓  Content eval complete  (iteration {iteration})", file=sys.stderr)
    if with_rate is not None and without_rate is not None:
        print(f"  Pass rate : {with_rate:.0%} (with skill)  vs  {without_rate:.0%} (baseline)", file=sys.stderr)
    elif with_rate is not None:
        print(f"  Pass rate : {with_rate:.0%}", file=sys.stderr)
    if report_path:
        print(f"  Report    : {report_path.resolve().as_uri()}", file=sys.stderr)
    print(f"  Next      : Review the report, then run content_improve to iterate.", file=sys.stderr)
    print(f"{sep}\n", file=sys.stderr)

    print(json.dumps({"benchmark_path": str(benchmark_path)}, indent=2))
    if args.no_tui:
        print(f"{_ts()} DONE benchmark_path={benchmark_path}", flush=True, file=sys.stderr)


if __name__ == "__main__":
    main()
