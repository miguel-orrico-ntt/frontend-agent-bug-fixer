"""Query runner and eval execution for desc optimize workflow."""

from __future__ import annotations

import asyncio
import threading
import time
import uuid
from pathlib import Path
from typing import Callable

from copilot import CopilotClient
from copilot.session import PermissionHandler

from scripts.desc.splitting import validate_eval_set
from scripts.utils import _ts, run_coro_sync


ProgressCallback = Callable[[str], None]


async def run_single_query_async(
    client: CopilotClient,
    query: str,
    skill_name: str,
    skill_description: str,
    timeout: int,
    project_root: str,
    model: "str | None" = None,
    token_acc: "list[int] | None" = None,
) -> dict[str, bool]:
    """Run one query and return trigger + timeout metadata."""
    unique_id = uuid.uuid4().hex[:8]
    clean_name = f"{skill_name}-skill-{unique_id}"
    skill_file_ref = (
        f"{project_root}/.github/skills/{skill_name}-workspace/"
        f"copilot-skill-evals/{clean_name}/SKILL.md"
    )
    system_message = {
        "content": (
            "You have access to the following skills. When a user's request matches "
            "a skill's description, invoke the skill by reading its file with the "
            "read_file tool.\n\n"
            f"Skill name: {clean_name}\n"
            f"Description: {skill_description}\n"
            f"File: {skill_file_ref}"
        )
    }

    triggered_flag = [False]
    done = asyncio.Event()

    async def on_pre_tool_use(input_data, invocation):
        tool_args = input_data.get("toolArgs", {})
        if clean_name in str(tool_args):
            triggered_flag[0] = True
            done.set()
            return {"permissionDecision": "deny", "modifiedArgs": tool_args}
        return {"permissionDecision": "allow", "modifiedArgs": tool_args}

    session_config: dict = {
        "on_permission_request": PermissionHandler.approve_all,
        "system_message": system_message,
        "hooks": {"on_pre_tool_use": on_pre_tool_use},
        "infinite_sessions": {"enabled": False},
    }
    if model:
        session_config["model"] = model

    timed_out = False

    async with await client.create_session(**session_config) as session:
        loop = asyncio.get_running_loop()
        lock = threading.Lock()
        last_activity = [time.monotonic()]

        def on_event(event):
            now = time.monotonic()
            with lock:
                last_activity[0] = now
            if token_acc is not None and event.type.value == "assistant.usage":
                input_t = getattr(event.data, "input_tokens", None) or 0
                output_t = getattr(event.data, "output_tokens", None) or 0
                with lock:
                    token_acc.append(int(input_t + output_t))
            if event.type.value == "session.idle":
                loop.call_soon_threadsafe(done.set)

        session.on(on_event)
        await session.send(query)

        while not done.is_set():
            now = time.monotonic()
            with lock:
                elapsed_since_activity = now - last_activity[0]
            remaining = timeout - elapsed_since_activity
            if remaining <= 0:
                timed_out = True
                break
            try:
                await asyncio.wait_for(done.wait(), timeout=remaining)
            except asyncio.TimeoutError:
                now = time.monotonic()
                with lock:
                    elapsed_since_activity = now - last_activity[0]
                if elapsed_since_activity >= timeout:
                    timed_out = True
                    break

    return {"triggered": triggered_flag[0], "timed_out": timed_out}


async def _run_eval_async(
    client: CopilotClient,
    eval_set: list[dict],
    skill_name: str,
    description: str,
    num_workers: int,
    timeout: int,
    project_root: Path,
    runs_per_query: int = 1,
    trigger_threshold: float = 0.5,
    model: "str | None" = None,
    on_progress: "ProgressCallback | None" = None,
    progress: "object | None" = None,
) -> dict:
    """Async implementation: run all queries concurrently via the Copilot SDK."""
    sem = asyncio.Semaphore(num_workers)
    t_start = time.monotonic()
    total_queries = len(eval_set) * runs_per_query
    completed = [0]

    if on_progress:
        on_progress(
            f"{_ts()} desc_optimize: eval start — {len(eval_set)} queries × {runs_per_query} runs"
        )

    async def bounded_query(item: dict, index: int, run_idx: int) -> tuple[dict, dict[str, bool]]:
        query = item["query"]
        eval_id = str(item.get("eval_id", item.get("id", index // runs_per_query)))
        async with sem:
            if progress:
                progress.update(eval_id, "trigger", run_idx, "running")  # type: ignore[union-attr]
            token_acc: list[int] = []
            result = await run_single_query_async(
                client,
                query,
                skill_name,
                description,
                timeout,
                str(project_root),
                model,
                token_acc=token_acc,
            )
            if result["timed_out"]:
                if progress:
                    progress.update(eval_id, "trigger", run_idx, "retry")  # type: ignore[union-attr]
                token_acc_retry: list[int] = []
                result = await run_single_query_async(
                    client,
                    query,
                    skill_name,
                    description,
                    timeout,
                    str(project_root),
                    model,
                    token_acc=token_acc_retry,
                )
                result["tokens"] = sum(token_acc) + sum(token_acc_retry)
            else:
                result["tokens"] = sum(token_acc)
            completed[0] += 1
            elapsed = int(time.monotonic() - t_start)
            should_trigger = item.get("should_trigger", True)
            if result["timed_out"]:
                status_str = "timeout"
                tui_status = "failed"
            elif result["triggered"] == should_trigger:
                status_str = "triggered" if result["triggered"] else "no-trigger"
                tui_status = "done"
            else:
                status_str = "triggered" if result["triggered"] else "no-trigger"
                tui_status = "failed"
            if progress:
                progress.update(eval_id, "trigger", run_idx, tui_status)  # type: ignore[union-attr]
            if on_progress:
                on_progress(
                    f"{_ts()} desc_optimize: eval [{completed[0]}/{total_queries}] "
                    f"{status_str} ({elapsed}s) — {query[:60]!r}"
                )
            return item, result

    all_items = [(item, run_idx) for item in eval_set for run_idx in range(1, runs_per_query + 1)]
    tasks = [bounded_query(item, idx, run_idx) for idx, (item, run_idx) in enumerate(all_items)]

    query_outcomes: dict[str, list[dict[str, bool]]] = {}
    query_items: dict[str, dict] = {}
    total_errors = 0

    raw_results = await asyncio.gather(*tasks, return_exceptions=True)
    for raw in raw_results:
        if isinstance(raw, Exception):
            total_errors += 1
            if on_progress:
                on_progress(f"{_ts()} desc_optimize: warning query failed: {raw}")
            continue
        item, result = raw
        query = item["query"]
        query_items[query] = item
        query_outcomes.setdefault(query, []).append(result)

    results = []
    for query, outcomes in query_outcomes.items():
        item = query_items[query]
        timeout_count = sum(1 for out in outcomes if out["timed_out"])
        effective_runs = len(outcomes) - timeout_count
        effective_triggers = sum(1 for out in outcomes if out["triggered"] and not out["timed_out"])
        trigger_rate = (effective_triggers / effective_runs) if effective_runs > 0 else 0.0
        should_trigger = item["should_trigger"]

        if effective_runs == 0:
            did_pass = False
            inconclusive = True
        else:
            inconclusive = False
            if should_trigger:
                did_pass = trigger_rate >= trigger_threshold
            else:
                did_pass = trigger_rate < trigger_threshold

        results.append({
            "query": query,
            "should_trigger": should_trigger,
            "trigger_rate": trigger_rate,
            "triggers": effective_triggers,
            "runs": len(outcomes),
            "effective_runs": effective_runs,
            "timeouts": timeout_count,
            "inconclusive": inconclusive,
            "pass": did_pass,
        })

    passed = sum(1 for item in results if item["pass"])
    total = len(results)
    inconclusive_queries = sum(1 for item in results if item["inconclusive"])
    total_timeouts = sum(item["timeouts"] for item in results)
    total_tokens = sum(out.get("tokens", 0) for outcomes in query_outcomes.values() for out in outcomes)

    if on_progress:
        elapsed_total = int(time.monotonic() - t_start)
        on_progress(
            f"{_ts()} desc_optimize: eval done — {passed}/{total} passed, "
            f"{total_timeouts} timeouts, {total_tokens} tokens, {elapsed_total}s"
        )

    return {
        "skill_name": skill_name,
        "description": description,
        "results": results,
        "summary": {
            "total": total,
            "passed": passed,
            "failed": total - passed,
            "inconclusive": inconclusive_queries,
            "timeouts": total_timeouts,
            "errors": total_errors,
            "total_tokens": total_tokens,
        },
    }


def run_eval(
    eval_set: list[dict],
    skill_name: str,
    description: str,
    num_workers: int,
    timeout: int,
    project_root: Path,
    runs_per_query: int = 1,
    trigger_threshold: float = 0.5,
    model: "str | None" = None,
    on_progress: "ProgressCallback | None" = None,
    progress: "object | None" = None,
) -> dict:
    """Run full eval set and return results."""
    validate_eval_set(eval_set)

    async def _run() -> dict:
        client = CopilotClient()
        await client.start()
        try:
            return await _run_eval_async(
                client=client,
                eval_set=eval_set,
                skill_name=skill_name,
                description=description,
                num_workers=num_workers,
                timeout=timeout,
                project_root=project_root,
                runs_per_query=runs_per_query,
                trigger_threshold=trigger_threshold,
                model=model,
                on_progress=on_progress,
                progress=progress,
            )
        finally:
            await client.stop()

    return run_coro_sync(_run())
