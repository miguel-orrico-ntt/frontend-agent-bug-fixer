"""Result aggregation and benchmark generation for content eval."""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from scripts.utils import (
    ProgressCallback,
    _emit_progress,
    _ts,
    bootstrap_delta_ci,
    calculate_stats,
    call_copilot_text,
    cohens_d,
)


def _load_run_results(benchmark_dir: Path) -> dict:
    runs_dir = benchmark_dir / "runs"
    if runs_dir.exists():
        search_dir = runs_dir
    elif list(benchmark_dir.glob("eval-*")):
        search_dir = benchmark_dir
    else:
        return {}

    results: dict[str, list] = {}
    for eval_idx, eval_dir in enumerate(sorted(search_dir.glob("eval-*"))):
        metadata_path = eval_dir / "eval_metadata.json"
        if metadata_path.exists():
            try:
                eval_id = json.loads(metadata_path.read_text()).get("eval_id", eval_idx)
            except (json.JSONDecodeError, OSError):
                eval_id = eval_idx
        else:
            try:
                eval_id = int(eval_dir.name.split("-")[1])
            except (ValueError, IndexError):
                eval_id = eval_idx

        for config_dir in sorted(eval_dir.iterdir()):
            if not config_dir.is_dir():
                continue
            run_dirs = sorted(config_dir.glob("run-*"))
            flat_grading = config_dir / "grading.json"
            if not run_dirs:
                if flat_grading.exists():
                    run_dirs = [config_dir]
                else:
                    continue

            config = config_dir.name
            results.setdefault(config, [])

            for run_dir in run_dirs:
                try:
                    run_number = int(run_dir.name.split("-")[1])
                except (IndexError, ValueError):
                    run_number = 1

                grading_file = run_dir / "grading.json"
                if not grading_file.exists():
                    continue
                try:
                    grading = json.loads(grading_file.read_text())
                except json.JSONDecodeError:
                    continue

                result = {
                    "eval_id": eval_id,
                    "run_number": run_number,
                    "pass_rate": grading.get("summary", {}).get("pass_rate", 0.0),
                    "passed": grading.get("summary", {}).get("passed", 0),
                    "failed": grading.get("summary", {}).get("failed", 0),
                    "total": grading.get("summary", {}).get("total", 0),
                }

                timing_obj: dict = {}
                timing_candidates = [run_dir / "timing.json", run_dir / "outputs" / "timing.json"]
                for timing_file in timing_candidates:
                    if timing_file.exists():
                        try:
                            timing_obj = json.loads(timing_file.read_text())
                        except json.JSONDecodeError:
                            timing_obj = {}
                        if timing_obj:
                            break
                if not timing_obj:
                    timing_obj = grading.get("timing", {})

                result["time_seconds"] = timing_obj.get("total_duration_seconds", 0.0)
                result["tokens"] = timing_obj.get("total_tokens", 0)
                result["input_tokens"] = timing_obj.get("input_tokens", 0)
                result["output_tokens"] = timing_obj.get("output_tokens", 0)
                result["reasoning_tokens"] = timing_obj.get("reasoning_tokens", 0)
                result["cache_read_tokens"] = timing_obj.get("cache_read_tokens", 0)
                result["cache_write_tokens"] = timing_obj.get("cache_write_tokens", 0)
                result["ttft_ms"] = timing_obj.get("ttft_ms")
                result["total_cost"] = timing_obj.get("total_cost")
                result["model"] = timing_obj.get("model", "")

                metrics = grading.get("execution_metrics") or {}
                result["tool_calls"] = timing_obj.get("tool_calls") or metrics.get("total_tool_calls", 0)
                result["output_chars"] = timing_obj.get("output_chars") or metrics.get("output_chars", 0)
                result["errors"] = metrics.get("errors_encountered", 0)
                result["expectations"] = grading.get("expectations", [])

                notes_summary = grading.get("user_notes_summary", {})
                notes = []
                notes.extend(notes_summary.get("uncertainties", []))
                notes.extend(notes_summary.get("needs_review", []))
                notes.extend(notes_summary.get("workarounds", []))
                result["notes"] = notes

                results[config].append(result)

    return results


def _aggregate_results(
    results: dict,
    primary_config: "str | None" = None,
    baseline_config: "str | None" = None,
) -> dict:
    run_summary: dict = {}
    configs = list(results.keys())
    for config in configs:
        runs = results.get(config, [])
        if not runs:
            run_summary[config] = {
                "pass_rate": {"mean": 0.0, "stddev": 0.0, "min": 0.0, "max": 0.0},
                "time_seconds": {"mean": 0.0, "stddev": 0.0, "min": 0.0, "max": 0.0},
                "tokens": {"mean": 0, "stddev": 0, "min": 0, "max": 0},
                "output_chars": {"mean": 0, "stddev": 0, "min": 0, "max": 0},
            }
            continue

        pass_rates = [item["pass_rate"] for item in runs]
        times = [item["time_seconds"] for item in runs]
        tokens = [item.get("tokens", 0) for item in runs]
        output_chars = [item.get("output_chars", 0) for item in runs]
        ttft_values = [item["ttft_ms"] for item in runs if item.get("ttft_ms") is not None]
        cost_values = [item["total_cost"] for item in runs if item.get("total_cost") is not None]

        entry: dict = {
            "pass_rate": calculate_stats(pass_rates),
            "time_seconds": calculate_stats(times),
            "tokens": calculate_stats(tokens),
            "output_chars": calculate_stats(output_chars),
        }
        if ttft_values:
            entry["ttft_ms"] = calculate_stats(ttft_values)
        if cost_values:
            entry["cost"] = calculate_stats(cost_values)
        run_summary[config] = entry

    if primary_config and primary_config in run_summary:
        selected_primary = primary_config
    elif "with_skill" in run_summary:
        selected_primary = "with_skill"
    elif configs:
        selected_primary = configs[0]
    else:
        selected_primary = ""

    if baseline_config and baseline_config in run_summary:
        selected_baseline = baseline_config
    elif "without_skill" in run_summary:
        selected_baseline = "without_skill"
    elif len(configs) >= 2:
        selected_baseline = configs[1] if configs[0] == selected_primary else configs[0]
    else:
        selected_baseline = ""

    primary = run_summary.get(selected_primary, {}) if selected_primary else {}
    baseline = run_summary.get(selected_baseline, {}) if selected_baseline else {}

    delta_pass_rate = primary.get("pass_rate", {}).get("mean", 0) - baseline.get("pass_rate", {}).get("mean", 0)
    delta_time = primary.get("time_seconds", {}).get("mean", 0) - baseline.get("time_seconds", {}).get("mean", 0)
    delta_tokens = primary.get("tokens", {}).get("mean", 0) - baseline.get("tokens", {}).get("mean", 0)
    delta_output_chars = primary.get("output_chars", {}).get("mean", 0) - baseline.get("output_chars", {}).get("mean", 0)
    delta_ttft = (
        (primary.get("ttft_ms") or {}).get("mean", 0) - (baseline.get("ttft_ms") or {}).get("mean", 0)
        if primary.get("ttft_ms") and baseline.get("ttft_ms") else None
    )
    delta_cost = (
        (primary.get("cost") or {}).get("mean", 0) - (baseline.get("cost") or {}).get("mean", 0)
        if primary.get("cost") and baseline.get("cost") else None
    )

    ci = None
    effect_size = None
    if selected_primary and selected_baseline:
        primary_rates = [item["pass_rate"] for item in results.get(selected_primary, [])]
        baseline_rates = [item["pass_rate"] for item in results.get(selected_baseline, [])]
        ci = bootstrap_delta_ci(primary_rates, baseline_rates)
        effect_size = cohens_d(primary_rates, baseline_rates)

    delta_entry: dict = {
        "primary": selected_primary,
        "baseline": selected_baseline,
        "pass_rate": f"{delta_pass_rate:+.2f}",
        "time_seconds": f"{delta_time:+.1f}",
        "tokens": f"{delta_tokens:+.0f}",
        "output_chars": f"{delta_output_chars:+.0f}",
        "pass_rate_ci95": [ci[0], ci[1]] if ci else None,
        "cohens_d": effect_size,
    }
    if delta_ttft is not None:
        delta_entry["ttft_ms"] = f"{delta_ttft:+.0f}"
    if delta_cost is not None:
        delta_entry["cost"] = f"{delta_cost:+.6f}"
    run_summary["delta"] = delta_entry
    return run_summary


def _aggregate_expectations(
    results: dict,
    primary_config: str = "with_skill",
    baseline_config: str = "without_skill",
) -> list[dict]:
    by_text: dict[str, dict] = {}
    for config, runs in results.items():
        for run in runs:
            for exp in run.get("expectations", []):
                text = exp.get("text")
                if not text:
                    continue
                bucket = by_text.setdefault(text, {"totals": {"passed": 0, "total": 0}, "by_config": {}})
                cfg_bucket = bucket["by_config"].setdefault(config, {"passed": 0, "total": 0, "run_results": []})
                passed = bool(exp.get("passed", False))
                cfg_bucket["total"] += 1
                bucket["totals"]["total"] += 1
                cfg_bucket["run_results"].append(1 if passed else 0)
                if passed:
                    cfg_bucket["passed"] += 1
                    bucket["totals"]["passed"] += 1

    summary: list[dict] = []
    for text, bucket in by_text.items():
        by_config = {}
        for config, stats in bucket["by_config"].items():
            total = stats["total"]
            run_results = stats.get("run_results", [])
            if len(run_results) > 1:
                mean_val = sum(run_results) / len(run_results)
                variance = sum((x - mean_val) ** 2 for x in run_results) / (len(run_results) - 1)
                flakiness = round(min(variance / 0.25, 1.0), 4) if variance > 0 else 0.0
            else:
                flakiness = 0.0
            by_config[config] = {
                "passed": stats["passed"],
                "total": total,
                "pass_rate": round((stats["passed"] / total), 4) if total else 0.0,
                "flakiness": flakiness,
            }

        total = bucket["totals"]["total"]
        primary_rate = by_config.get(primary_config, {}).get("pass_rate")
        baseline_rate = by_config.get(baseline_config, {}).get("pass_rate")
        discrimination_index = (
            round(primary_rate - baseline_rate, 4)
            if primary_rate is not None and baseline_rate is not None
            else None
        )
        all_rates = [value.get("pass_rate", 0) for value in by_config.values()]
        non_discriminating = bool(all(rate >= 0.9 for rate in all_rates) or all(rate <= 0.1 for rate in all_rates))

        summary.append({
            "text": text,
            "passed": bucket["totals"]["passed"],
            "total": total,
            "pass_rate": round((bucket["totals"]["passed"] / total), 4) if total else 0.0,
            "by_config": by_config,
            "discrimination_index": discrimination_index,
            "non_discriminating": non_discriminating,
        })

    summary.sort(key=lambda item: item["pass_rate"])
    return summary


def generate_benchmark(
    benchmark_dir: Path,
    skill_name: str = "",
    skill_path: str = "",
    executor_model: str = "",
    runs_override: "int | None" = None,
    primary_config: "str | None" = None,
    baseline_config: "str | None" = None,
) -> dict:
    """Generate benchmark.json from run directories."""
    results = _load_run_results(benchmark_dir)
    run_summary = _aggregate_results(results, primary_config=primary_config, baseline_config=baseline_config)
    selected_primary = run_summary.get("delta", {}).get("primary", "with_skill")
    selected_baseline = run_summary.get("delta", {}).get("baseline", "without_skill")
    expectation_summary = _aggregate_expectations(results, selected_primary, selected_baseline)

    runs: list[dict] = []
    for config in results:
        for result in results[config]:
            runs.append({
                "eval_id": result["eval_id"],
                "configuration": config,
                "model": result.get("model") or executor_model,
                "run_number": result["run_number"],
                "result": {
                    "pass_rate": result["pass_rate"],
                    "passed": result["passed"],
                    "failed": result["failed"],
                    "total": result["total"],
                    "time_seconds": result["time_seconds"],
                    "tokens": result.get("tokens", 0),
                    "input_tokens": result.get("input_tokens", 0),
                    "output_tokens": result.get("output_tokens", 0),
                    "reasoning_tokens": result.get("reasoning_tokens", 0),
                    "cache_read_tokens": result.get("cache_read_tokens", 0),
                    "cache_write_tokens": result.get("cache_write_tokens", 0),
                    "ttft_ms": result.get("ttft_ms"),
                    "total_cost": result.get("total_cost"),
                    "output_chars": result.get("output_chars", 0),
                    "tool_calls": result.get("tool_calls", 0),
                    "errors": result.get("errors", 0),
                },
                "expectations": result["expectations"],
                "notes": result["notes"],
            })

    eval_ids = sorted(set(item["eval_id"] for config in results.values() for item in config))
    per_eval_counts = Counter((config, item["eval_id"]) for config, run_items in results.items() for item in run_items)
    runs_per_configuration = runs_override if runs_override is not None else max(per_eval_counts.values(), default=0)

    per_eval_lift: list[dict] = []
    for eval_id in eval_ids:
        primary_runs = [item for item in results.get(selected_primary, []) if item["eval_id"] == eval_id]
        baseline_runs = [item for item in results.get(selected_baseline, []) if item["eval_id"] == eval_id]
        if primary_runs and baseline_runs:
            primary_rate = sum(item["pass_rate"] for item in primary_runs) / len(primary_runs)
            baseline_rate = sum(item["pass_rate"] for item in baseline_runs) / len(baseline_runs)
            per_eval_lift.append({
                "eval_id": eval_id,
                "primary_pass_rate": round(primary_rate, 4),
                "baseline_pass_rate": round(baseline_rate, 4),
                "delta": round(primary_rate - baseline_rate, 4),
            })

    failure_category_summary: dict[str, int] = {}
    for config_runs in results.values():
        for run in config_runs:
            for exp in run.get("expectations", []):
                if not exp.get("passed", True):
                    category = exp.get("failure_category")
                    if category:
                        failure_category_summary[category] = failure_category_summary.get(category, 0) + 1

    return {
        "metadata": {
            "skill_name": skill_name or "<skill-name>",
            "skill_path": skill_path or "<path/to/skill>",
            "executor_model": executor_model,
            "analyzer_model": "<model-name>",
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "evals_run": eval_ids,
            "runs_per_configuration": runs_per_configuration,
        },
        "runs": runs,
        "run_summary": run_summary,
        "expectation_summary": expectation_summary,
        "per_eval_lift": per_eval_lift,
        "failure_category_summary": failure_category_summary,
        "notes": [],
    }


_ANALYSIS_SYSTEM_PROMPT = """\
You are an expert evaluator analyzing benchmark results for a GitHub Copilot skill.

Your job is to write a clear, insightful AI analysis of the benchmark results provided.
Explain:
1. Whether the skill is effective.
2. How confident we can be in the results.
3. What failure patterns suggest.
4. Actionable recommendations.

Guidelines:
- Be concise but thorough. Target 4-8 paragraphs.
- Use concrete numbers from the data.
- Note confidence limitations when sample size is small.
- Note non-discriminating assertions or high flakiness.
- End with 2-3 specific recommendations.

Write only markdown analysis text.
"""


def _build_analysis_prompt(benchmark: dict) -> str:
    metadata = benchmark.get("metadata", {})
    summary = benchmark.get("run_summary", {})
    per_eval = benchmark.get("per_eval_lift", [])
    exp_summary = benchmark.get("expectation_summary", [])
    failure_cats = benchmark.get("failure_category_summary", {})

    lines = [
        "# Benchmark Results for AI Analysis",
        "",
        f"**Skill**: {metadata.get('skill_name', 'unknown')}",
        f"**Model**: {metadata.get('executor_model', 'unknown')}",
        f"**Evals**: {len(metadata.get('evals_run', []))}",
        f"**Runs per config**: {metadata.get('runs_per_configuration', '?')}",
        "",
        "## Aggregate Metrics",
        "",
    ]

    configs = [key for key in summary if key != "delta"]
    for config in configs:
        conf = summary[config]
        label = config.replace("_", " ").title()
        lines.append(f"### {label}")
        if conf.get("pass_rate"):
            lines.append(f"- Pass rate: {conf['pass_rate']['mean']*100:.1f}% +/- {conf['pass_rate']['stddev']*100:.1f}%")
        if conf.get("time_seconds") and conf["time_seconds"]["mean"] > 0:
            lines.append(f"- Time: {conf['time_seconds']['mean']:.1f}s +/- {conf['time_seconds']['stddev']:.1f}s")
        if conf.get("tokens") and conf["tokens"]["mean"] > 0:
            lines.append(f"- Tokens: {int(conf['tokens']['mean']):,} +/- {int(conf['tokens']['stddev']):,}")
        lines.append("")

    delta = summary.get("delta", {})
    lines.extend([
        "## Delta (primary - baseline)",
        "",
        f"- Pass rate delta: {delta.get('pass_rate', 'n/a')}",
    ])
    if delta.get("pass_rate_ci95"):
        ci = delta["pass_rate_ci95"]
        lines.append(f"- 95% CI: [{ci[0]*100:.1f}, {ci[1]*100:.1f}]pp")
    if delta.get("cohens_d") is not None:
        lines.append(f"- Cohen's d: {delta['cohens_d']:.3f}")
    if delta.get("time_seconds"):
        lines.append(f"- Time delta: {delta['time_seconds']}s")
    if delta.get("tokens"):
        lines.append(f"- Token delta: {delta['tokens']}")
    lines.append("")

    if per_eval:
        lines.extend(["## Per-Eval Lift", ""])
        for item in per_eval:
            lines.append(
                f"- Eval {item['eval_id']}: primary={item['primary_pass_rate']*100:.0f}%, "
                f"baseline={item['baseline_pass_rate']*100:.0f}%, delta={item['delta']*100:+.0f}pp"
            )
        lines.append("")

    if exp_summary:
        non_disc = [item for item in exp_summary if item.get("non_discriminating")]
        lines.extend(["## Assertion Quality", "", f"- Total assertions tracked: {len(exp_summary)}"])
        if non_disc:
            lines.append(f"- Non-discriminating assertions: {len(non_disc)}")
        lines.append("")

    if failure_cats:
        lines.extend(["## Failure Categories", ""])
        for category, count in sorted(failure_cats.items(), key=lambda kv: -kv[1]):
            lines.append(f"- {category}: {count}")
        lines.append("")

    return "\n".join(lines)


async def _interpret_benchmark(
    benchmark_path: Path,
    model: "str | None",
    on_progress: "ProgressCallback | None" = None,
) -> str:
    benchmark = json.loads(benchmark_path.read_text())
    prompt = _build_analysis_prompt(benchmark)
    full_prompt = f"{_ANALYSIS_SYSTEM_PROMPT}\n\n---\n\n{prompt}\n\nProvide the analysis now."
    response, usage = await call_copilot_text(
        prompt=full_prompt,
        model=model,
        timeout_seconds=180,
        on_progress=on_progress,
    )
    _emit_progress(
        on_progress,
        f"{_ts()} content_eval: analysis usage ({usage['input_tokens']}+{usage['output_tokens']} tokens)",
    )
    return response.strip()
