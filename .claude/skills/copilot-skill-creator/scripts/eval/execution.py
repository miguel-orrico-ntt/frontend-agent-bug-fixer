"""Sandboxed session handler and test-case runner for content eval."""

from __future__ import annotations

import asyncio
import json
import os
import threading
import time
from pathlib import Path
from typing import Callable

from copilot import CopilotClient, SubprocessConfig
from copilot.generated.session_events import PermissionRequest
from copilot.session import PermissionRequestResult

from scripts.utils import (
    ProgressCallback,
    _emit_progress,
    _ts,
    run_coro_sync,
    wait_for_session_idle,
)


def _make_sandboxed_handler(
    allowed_dir: Path,
) -> "Callable[[PermissionRequest, dict], PermissionRequestResult]":
    """Create a permission handler that constrains writes to allowed_dir.

    - write: allowed only if target resolves inside allowed_dir
    - shell: denied (agent can bypass path checks via shell commands)
    - read: allowed everywhere (model needs to investigate code)
    - everything else: allowed
    """
    allowed_resolved = str(allowed_dir.resolve())
    allowed = allowed_resolved + os.sep

    def _is_allowed_target(file_name: str | None) -> bool:
        if not file_name:
            return False
        target = os.path.realpath(file_name)
        return target == allowed_resolved or (target + os.sep).startswith(allowed)

    def handler(request: PermissionRequest, invocation: dict) -> PermissionRequestResult:
        kind = request.kind.value if hasattr(request.kind, "value") else str(request.kind)

        if kind == "write":
            if not _is_allowed_target(request.file_name):
                return PermissionRequestResult(kind="reject")

        if kind == "shell":
            return PermissionRequestResult(kind="reject")

        return PermissionRequestResult(kind="approve-once")

    return handler


async def _run_test_case_async(
    client: CopilotClient,
    prompt: str,
    skill_path: Path | None,
    run_dir: Path,
    model: str | None,
    timeout: int,
    on_progress: ProgressCallback | None = None,
) -> dict:
    """Run one eval case inside an existing client and return timing info."""
    outputs_dir = run_dir / "outputs"
    outputs_dir.mkdir(parents=True, exist_ok=True)

    system_lines = [
        "You are executing an evaluation task.",
        "CRITICAL INSTRUCTION: You MUST produce a TEXT response with your complete analysis.",
        "Do NOT rely solely on tool calls. Your text response IS the deliverable.",
        "If tools are unavailable or return empty results, still produce your full analysis based on what you know.",
        f"Your WORKING DIRECTORY is: {outputs_dir.resolve()}",
        f"ALL files you create MUST be inside this directory. Do NOT create files, directories, or projects outside it.",
        f"Output directory: {outputs_dir.resolve()}",
        "If the task involves creating a project (e.g., Go, Node.js, Python package), "
        f"initialize it inside {outputs_dir.resolve()} — never in the parent or CWD.",
        f"MANDATORY: Write your COMPLETE response (analysis, findings, recommendations) to {(outputs_dir / 'transcript.md').resolve()}",
        "You MUST write transcript.md even if you cannot access external tools or code files.",
        "If you cannot execute tool calls, write what you WOULD do and your analysis based on available information.",
        "Do not ask for confirmation — complete the task end-to-end.",
    ]

    session_config: dict = {
        "on_permission_request": _make_sandboxed_handler(outputs_dir),
        "system_message": {"content": "\n".join(system_lines)},
        "working_directory": str(outputs_dir.resolve()),
        "enable_config_discovery": False,
        "infinite_sessions": {"enabled": False},
    }
    if skill_path is not None:
        session_config["skill_directories"] = [str(skill_path.resolve())]
    if model:
        session_config["model"] = model

    token_usage = {
        "input_tokens": 0,
        "output_tokens": 0,
        "reasoning_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
    }
    ttft_ms: int | None = None
    usage_model = ""
    assistant_messages: list[str] = []
    event_log: list[str] = []  # debug: capture all events
    done = asyncio.Event()
    wall_start = time.monotonic()

    label = (f"skill={skill_path.name}" if skill_path else "baseline") + f" prompt={prompt[:40]!r}"
    _emit_progress(on_progress, f"{_ts()} content_eval: run start {label}")

    async with await client.create_session(**session_config) as session:
        loop = asyncio.get_running_loop()
        lock = threading.Lock()
        last_activity = [time.monotonic()]

        def on_event(event) -> None:
            nonlocal ttft_ms, usage_model
            now = time.monotonic()
            with lock:
                last_activity[0] = now
            etype = event.type.value if hasattr(event.type, "value") else str(event.type)

            # Debug: log all events
            elapsed = round(now - wall_start, 2)
            data_repr = ""
            evdata = getattr(event, "data", None)
            if etype == "assistant.message":
                content_preview = (getattr(evdata, "content", "") or "")[:200]
                tool_reqs_raw = getattr(evdata, "tool_requests", None) or []
                data_repr = f"content({len(content_preview)}chars)={content_preview!r} tool_requests={len(tool_reqs_raw)}"
            elif etype in ("assistant.streaming_delta", "assistant.message_delta"):
                delta = getattr(evdata, "content", "") or getattr(evdata, "delta", "") or ""
                data_repr = f"delta({len(delta)}chars)={delta[:100]!r}"
            elif etype.startswith("tool."):
                tool_name = getattr(evdata, "tool_name", "") or getattr(evdata, "name", "") or ""
                data_repr = f"tool={tool_name}"
            elif etype == "session.error":
                msg = getattr(evdata, "message", "") or str(evdata)[:200]
                data_repr = f"error={msg!r}"
            with lock:
                event_log.append(f"[{elapsed}s] {etype}: {data_repr}")

            if etype == "assistant.usage":
                data = evdata
                inp = int(getattr(data, "input_tokens", 0) or 0)
                out = int(getattr(data, "output_tokens", 0) or 0)
                reasoning = int(getattr(data, "reasoning_tokens", 0) or 0)
                cache_r = int(getattr(data, "cache_read_tokens", 0) or 0)
                cache_w = int(getattr(data, "cache_write_tokens", 0) or 0)
                turn_ttft = getattr(data, "ttft_ms", None)
                turn_model = getattr(data, "model", None)

                if inp or out or reasoning or cache_r or cache_w or turn_ttft is not None:
                    with lock:
                        token_usage["input_tokens"] += inp
                        token_usage["output_tokens"] += out
                        token_usage["reasoning_tokens"] += reasoning
                        token_usage["cache_read_tokens"] += cache_r
                        token_usage["cache_write_tokens"] += cache_w
                        if ttft_ms is None and isinstance(turn_ttft, (int, float)):
                            ttft_ms = int(turn_ttft)
                        if not usage_model and isinstance(turn_model, str):
                            usage_model = turn_model
            elif etype == "assistant.message":
                data = evdata
                content = (getattr(data, "content", "") or "").strip()
                if content:
                    with lock:
                        assistant_messages.append(content)
                # Also capture tool request descriptions as context
                tool_reqs = getattr(data, "tool_requests", None) or []
                for tr in tool_reqs:
                    tool_name = getattr(tr, "tool_name", "") or getattr(tr, "name", "") or ""
                    tool_input = getattr(tr, "input", None) or getattr(tr, "arguments", None) or {}
                    if tool_name:
                        with lock:
                            assistant_messages.append(
                                f"[Tool call: {tool_name}({json.dumps(tool_input) if isinstance(tool_input, dict) else str(tool_input)[:200]})]"
                            )
            elif etype == "session.idle":
                loop.call_soon_threadsafe(done.set)

        session.on(on_event)
        await session.send(prompt)

        timed_out = await wait_for_session_idle(done, lock, last_activity, timeout)

        # If the model didn't produce a substantial structured response,
        # send a follow-up to force it to write the full analysis.
        transcript_path = outputs_dir / "transcript.md"
        needs_followup = False
        if not timed_out:
            if transcript_path.exists():
                try:
                    content_len = len(transcript_path.read_text(encoding="utf-8"))
                    # If the model wrote transcript.md but it's too short
                    # (< 500 chars), it's likely just tool-call captures
                    needs_followup = content_len < 500
                except OSError:
                    needs_followup = True
            else:
                needs_followup = True

        if needs_followup:
            _emit_progress(
                on_progress,
                f"{_ts()} content_eval: no text response — sending follow-up prompt",
            )
            done.clear()
            with lock:
                last_activity[0] = time.monotonic()
            followup = (
                "You did not produce a complete structured response. "
                "Based on the user's bug report and whatever you discovered, "
                "write your COMPLETE analysis NOW. You MUST include these sections: "
                "## Root cause, ## Why users see this, ## Suspect location, ## Recommended fix. "
                "Also state what GitNexus calls you would have made (gitnexus_query, gitnexus_context, READ gitnexus://repo/...). "
                "If you would escalate to a squad, describe the squad design with bugN- naming. "
                f"Write this to {(outputs_dir / 'transcript.md').resolve()}"
            )
            await session.send(followup)
            await wait_for_session_idle(done, lock, last_activity, timeout)

        if timed_out:
            _emit_progress(
                on_progress,
                f"{_ts()} content_eval: run timeout after {timeout}s of inactivity — {label}",
            )

    duration_ms = int((time.monotonic() - wall_start) * 1000)
    with lock:
        total_tokens = token_usage["input_tokens"] + token_usage["output_tokens"]
        messages = list(assistant_messages)
        all_events = list(event_log)

    # Write debug event log
    debug_log_path = run_dir / "event_log.txt"
    debug_log_path.write_text("\n".join(all_events), encoding="utf-8")
    timing: dict = {
        "input_tokens": token_usage["input_tokens"],
        "output_tokens": token_usage["output_tokens"],
        "reasoning_tokens": token_usage["reasoning_tokens"],
        "cache_read_tokens": token_usage["cache_read_tokens"],
        "cache_write_tokens": token_usage["cache_write_tokens"],
        "total_tokens": total_tokens,
        "duration_ms": duration_ms,
        "total_duration_seconds": round(duration_ms / 1000, 1),
        "ttft_ms": ttft_ms,
        "model": usage_model or (model or ""),
    }
    (run_dir / "timing.json").write_text(json.dumps(timing, indent=2))

    transcript_path = outputs_dir / "transcript.md"
    if not transcript_path.exists() and messages:
        transcript_path.write_text(
            "## SDK Session Transcript\n\n" + "\n\n".join(messages),
            encoding="utf-8",
        )

    return timing


def run_test_case(
    prompt: str,
    run_dir: Path,
    model: str | None = None,
    skill_path: Path | None = None,
    timeout: int = 300,
    on_progress: ProgressCallback | None = None,
) -> dict:
    """Synchronous entry point for running one eval test case."""
    outputs_dir = run_dir / "outputs"
    outputs_dir.mkdir(parents=True, exist_ok=True)
    client = CopilotClient(SubprocessConfig(cwd=str(outputs_dir.resolve())))

    async def _run() -> dict:
        await client.start()
        try:
            return await _run_test_case_async(
                client=client,
                prompt=prompt,
                skill_path=skill_path,
                run_dir=run_dir,
                model=model,
                timeout=timeout,
                on_progress=on_progress,
            )
        finally:
            await client.stop()

    return run_coro_sync(_run())
