"""Feedback reading and polling for content improve workflow."""

from __future__ import annotations

import json
import time
from pathlib import Path

from scripts.utils import _ts


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text())


def wait_for_feedback(
    iter_dir: Path,
    poll_interval: int = 3,
    timeout: int = 3600,
    on_progress=None,
) -> list[dict]:
    """Wait until feedback.json exists with status=complete and return reviews."""
    feedback_path = iter_dir / "feedback.json"
    start = time.monotonic()
    if on_progress:
        on_progress(f"{_ts()} content_improve: waiting for {feedback_path}")

    while True:
        if feedback_path.exists():
            try:
                data = _read_json(feedback_path)
            except (json.JSONDecodeError, OSError):
                data = {}

            if data.get("status") == "complete":
                reviews = data.get("reviews", [])
                if on_progress:
                    on_progress(
                        f"{_ts()} content_improve: feedback complete "
                        f"({len(reviews)} review entries)"
                    )
                return reviews if isinstance(reviews, list) else []

        if (time.monotonic() - start) > timeout:
            raise TimeoutError(
                f"Timed out waiting for feedback at {feedback_path} after {timeout}s"
            )

        time.sleep(max(1, poll_interval))


def read_feedback(iter_dir: Path) -> list[dict]:
    """Load non-empty user feedback entries from feedback.json."""
    feedback_path = iter_dir / "feedback.json"
    if not feedback_path.exists():
        return []

    try:
        data = _read_json(feedback_path)
    except (json.JSONDecodeError, OSError):
        return []
    reviews = data.get("reviews", [])
    if not isinstance(reviews, list):
        return []

    filtered: list[dict] = []
    for item in reviews:
        if not isinstance(item, dict):
            continue
        feedback = str(item.get("feedback", "")).strip()
        if feedback:
            filtered.append(item)
    return filtered
