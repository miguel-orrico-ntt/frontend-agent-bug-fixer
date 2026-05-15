"""Shared utilities for copilot-skill-creator scripts."""

from __future__ import annotations

import asyncio
import json
import math
import random
import re
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

import yaml


ProgressCallback = Callable[[str], None]


def _ts() -> str:
    """Return current local time as [HH:MM:SS] prefix for progress lines."""
    return datetime.now().strftime("[%H:%M:%S]")


def _emit_progress(on_progress: ProgressCallback | None, message: str) -> None:
    if on_progress:
        on_progress(message)


async def wait_for_session_idle(
    done: asyncio.Event,
    lock: threading.Lock,
    last_activity: list[float],
    timeout_seconds: float,
) -> bool:
    """Wait for session idle with rolling inactivity timeout.

    Returns True when timed out due to inactivity, False when the done event
    was observed before timeout.
    """
    while not done.is_set():
        now = time.monotonic()
        with lock:
            idle_for = now - last_activity[0]
        remaining = timeout_seconds - idle_for
        if remaining <= 0:
            return True
        try:
            await asyncio.wait_for(done.wait(), timeout=remaining)
        except asyncio.TimeoutError:
            now = time.monotonic()
            with lock:
                idle_for = now - last_activity[0]
            if idle_for >= timeout_seconds:
                return True
    return False


def parse_tagged_json(response_text: str, tag: str) -> list[dict]:
    """Extract a JSON array from a tagged region in a model response.

    Looks for ``<tag>...</tag>`` first; falls back to the first bare JSON array.
    Raises ValueError if no valid JSON array is found.
    """
    pattern = rf"<{re.escape(tag)}>\s*(.*?)\s*</{re.escape(tag)}>"
    match = re.search(pattern, response_text, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group(1).strip())
        except json.JSONDecodeError:
            data = None
    else:
        data = None
        decoder = json.JSONDecoder()
        for idx, ch in enumerate(response_text):
            if ch != "[":
                continue
            try:
                parsed, _ = decoder.raw_decode(response_text[idx:])
                if isinstance(parsed, list):
                    data = parsed
                    break
            except json.JSONDecodeError:
                continue

    if not isinstance(data, list):
        raise ValueError(
            f"Could not parse a JSON array from <{tag}> in model response.\n"
            f"Response snippet: {response_text[:500]!r}"
        )
    return data


def compute_classification_metrics(tp: int, fp: int, fn: int, tn: int) -> dict[str, float]:
    """Compute precision/recall/accuracy/f1 for binary classification."""
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    total = tp + tn + fp + fn
    accuracy = (tp + tn) / total if total > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return {
        "precision": precision,
        "recall": recall,
        "accuracy": accuracy,
        "f1": f1,
    }


async def call_copilot_text(
    prompt: str,
    model: str | None,
    timeout_seconds: int = 120,
    on_progress: ProgressCallback | None = None,
    client: "object | None" = None,
) -> tuple[str, dict[str, int]]:
    """Send a prompt through Copilot SDK and return (response_text, token_usage).

    Token usage keys: input_tokens, output_tokens, reasoning_tokens,
    cache_read_tokens, cache_write_tokens.

    If *client* is provided it must already be started; the caller owns its
    lifecycle.  When omitted a new CopilotClient is created and stopped
    automatically.
    """
    # Import lazily so non-SDK scripts can still import this module.
    from copilot import CopilotClient
    from copilot.session import PermissionHandler

    config: dict = {
        "on_permission_request": PermissionHandler.approve_all,
        "infinite_sessions": {"enabled": False},
    }
    if model:
        config["model"] = model

    result_text: list[str] = []
    usage = {
        "input_tokens": 0,
        "output_tokens": 0,
        "reasoning_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
    }

    owns_client = client is None
    if owns_client:
        client = CopilotClient()
        await client.start()

    t_start = time.monotonic()
    _emit_progress(on_progress, f"{_ts()} sdk: start model call")
    try:
        async with await client.create_session(**config) as session:
            loop = asyncio.get_running_loop()
            done = asyncio.Event()
            lock = threading.Lock()
            last_activity = [time.monotonic()]

            def on_event(event) -> None:
                now = time.monotonic()
                with lock:
                    last_activity[0] = now
                etype = getattr(getattr(event, "type", None), "value", None) or str(
                    getattr(event, "type", "")
                )
                if etype == "assistant.usage":
                    data = getattr(event, "data", None)
                    inp = int(getattr(data, "input_tokens", 0) or 0)
                    out = int(getattr(data, "output_tokens", 0) or 0)
                    reasoning = int(getattr(data, "reasoning_tokens", 0) or 0)
                    cache_r = int(getattr(data, "cache_read_tokens", 0) or 0)
                    cache_w = int(getattr(data, "cache_write_tokens", 0) or 0)

                    with lock:
                        usage["input_tokens"] += inp
                        usage["output_tokens"] += out
                        usage["reasoning_tokens"] += reasoning
                        usage["cache_read_tokens"] += cache_r
                        usage["cache_write_tokens"] += cache_w

                    elapsed = int(time.monotonic() - t_start)
                    _emit_progress(
                        on_progress,
                        f"{_ts()} sdk: turn complete ({inp}+{out} tokens, {elapsed}s)",
                    )
                elif etype == "assistant.message":
                    content = (getattr(getattr(event, "data", None), "content", "") or "").strip()
                    if content:
                        with lock:
                            result_text.append(content)
                elif etype == "session.idle":
                    loop.call_soon_threadsafe(done.set)

            session.on(on_event)
            await session.send(prompt)

            timed_out = await wait_for_session_idle(done, lock, last_activity, timeout_seconds)
            if timed_out:
                _emit_progress(
                    on_progress,
                    f"{_ts()} sdk: timeout after {timeout_seconds}s of inactivity",
                )

        with lock:
            response_text = "".join(result_text)
            usage_out = dict(usage)
        return response_text, usage_out
    finally:
        if owns_client:
            await client.stop()


def run_coro_sync(coro) -> Any:
    """Run a coroutine from sync code, even when an event loop is active."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)

    result_holder: dict[str, Any] = {}
    error_holder: dict[str, BaseException] = {}

    def _runner() -> None:
        try:
            result_holder["value"] = asyncio.run(coro)
        except BaseException as exc:  # pragma: no cover - defensive passthrough
            error_holder["error"] = exc

    thread = threading.Thread(target=_runner, daemon=False)
    thread.start()
    thread.join()

    if "error" in error_holder:
        raise error_holder["error"]
    return result_holder.get("value")



def parse_skill_md(skill_path: Path) -> tuple[str, str, str]:
    """Parse a SKILL.md file, returning (name, description, full_content)."""
    content = (skill_path / "SKILL.md").read_text()
    lines = content.split("\n")

    if lines[0].strip() != "---":
        raise ValueError("SKILL.md missing frontmatter (no opening ---)")

    end_idx = None
    for i, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            end_idx = i
            break

    if end_idx is None:
        raise ValueError("SKILL.md missing frontmatter (no closing ---)")

    frontmatter_text = "\n".join(lines[1:end_idx])
    try:
        parsed = yaml.safe_load(frontmatter_text) if frontmatter_text.strip() else {}
    except yaml.YAMLError as exc:
        raise ValueError("SKILL.md frontmatter is not valid YAML") from exc

    if parsed is None:
        parsed = {}
    if not isinstance(parsed, dict):
        raise ValueError("SKILL.md frontmatter must be a YAML mapping")

    name = parsed.get("name", "")
    description = parsed.get("description", "")
    if name is None:
        name = ""
    if description is None:
        description = ""
    if not isinstance(name, str):
        name = str(name)
    if not isinstance(description, str):
        description = str(description)

    return name, description, content


# ---------------------------------------------------------------------------
# Text extraction helpers
# ---------------------------------------------------------------------------


def extract_tag(text: str, tag: str) -> str:
    """Extract string content from ``<tag>...</tag>``. Returns stripped text if no tags found."""
    match = re.search(rf"<{re.escape(tag)}>\s*(.*?)\s*</{re.escape(tag)}>", text, re.DOTALL)
    if match:
        return match.group(1).strip()
    return text.strip()


def strip_markdown_fence(text: str) -> str:
    """Strip triple-backtick markdown fences wrapping entire text."""
    stripped = text.strip()
    fence_match = re.match(r"^```(?:markdown|md)?\n([\s\S]*?)\n```$", stripped)
    if fence_match:
        return fence_match.group(1).strip()
    return stripped


# ---------------------------------------------------------------------------
# File I/O helpers
# ---------------------------------------------------------------------------


def load_text_if_exists(path: Path, default: str = "") -> str:
    """Safely read text file. Returns *default* if not found or on error."""
    if path.exists() and path.is_file():
        try:
            return path.read_text()
        except OSError:
            return default
    return default


def load_json_if_exists(path: Path) -> dict:
    """Safely read JSON file. Returns {} if not found or invalid."""
    if path.exists() and path.is_file():
        try:
            data = json.loads(path.read_text())
            return data if isinstance(data, dict) else {}
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


# ---------------------------------------------------------------------------
# Statistics helpers
# ---------------------------------------------------------------------------


def calculate_stats(values: list[float]) -> dict:
    """Compute mean, stddev, min, max from a list of values."""
    if not values:
        return {"mean": 0.0, "stddev": 0.0, "min": 0.0, "max": 0.0}
    n = len(values)
    mean = sum(values) / n
    stddev = 0.0
    if n > 1:
        variance = sum((x - mean) ** 2 for x in values) / (n - 1)
        stddev = math.sqrt(variance)
    return {
        "mean": round(mean, 4),
        "stddev": round(stddev, 4),
        "min": round(min(values), 4),
        "max": round(max(values), 4),
    }


def bootstrap_delta_ci(
    a_values: list[float],
    b_values: list[float],
    iterations: int = 2000,
    confidence: float = 0.95,
) -> tuple[float, float] | None:
    """95% CI for difference of means via bootstrap resampling."""
    if not a_values or not b_values:
        return None
    rng = random.Random(42)
    deltas: list[float] = []
    for _ in range(iterations):
        a_sample = [rng.choice(a_values) for _ in range(len(a_values))]
        b_sample = [rng.choice(b_values) for _ in range(len(b_values))]
        deltas.append((sum(a_sample) / len(a_sample)) - (sum(b_sample) / len(b_sample)))
    deltas.sort()
    alpha = (1.0 - confidence) / 2.0
    low_idx = max(0, int(alpha * len(deltas)) - 1)
    high_idx = min(len(deltas) - 1, int((1.0 - alpha) * len(deltas)) - 1)
    return round(deltas[low_idx], 4), round(deltas[high_idx], 4)


def cohens_d(a_values: list[float], b_values: list[float]) -> float | None:
    """Compute Cohen's d effect size."""
    if len(a_values) < 2 or len(b_values) < 2:
        return None
    mean_a = sum(a_values) / len(a_values)
    mean_b = sum(b_values) / len(b_values)
    var_a = sum((x - mean_a) ** 2 for x in a_values) / (len(a_values) - 1)
    var_b = sum((x - mean_b) ** 2 for x in b_values) / (len(b_values) - 1)
    pooled_std = math.sqrt((var_a + var_b) / 2)
    if pooled_std == 0:
        return None
    return round((mean_a - mean_b) / pooled_std, 4)
