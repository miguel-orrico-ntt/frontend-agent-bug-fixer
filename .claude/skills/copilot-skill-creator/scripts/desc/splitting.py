"""Eval set validation and train/test splitting for desc optimize workflow."""

from __future__ import annotations

import json
import random
from pathlib import Path


def validate_eval_set(eval_set: list[dict]) -> None:
    """Validate eval set shape and disallow duplicate query text."""
    if not isinstance(eval_set, list):
        raise ValueError("Eval set must be a JSON array")

    seen: set[str] = set()
    duplicates: set[str] = set()
    for idx, item in enumerate(eval_set):
        if not isinstance(item, dict):
            raise ValueError(f"Eval item at index {idx} must be an object")
        if "query" not in item or "should_trigger" not in item:
            raise ValueError(
                f"Eval item at index {idx} must include 'query' and 'should_trigger'"
            )
        if not isinstance(item["query"], str):
            raise ValueError(f"Eval item at index {idx} has non-string 'query'")
        if not isinstance(item["should_trigger"], bool):
            raise ValueError(f"Eval item at index {idx} has non-boolean 'should_trigger'")
        query = item["query"]
        if query in seen:
            duplicates.add(query)
        seen.add(query)
    if duplicates:
        preview = ", ".join(sorted(duplicates)[:3])
        raise ValueError(
            f"Eval set contains duplicate query text, which is unsupported: {preview}"
        )


def load_eval_set(path: Path, require_non_empty: bool = True) -> list[dict]:
    """Load and validate an eval set JSON file."""
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        raise ValueError(f"Eval set at {path} is not valid JSON") from exc

    validate_eval_set(data)
    if require_non_empty and not data:
        raise ValueError(f"Eval set at {path} must be a non-empty JSON array")
    return data


def split_eval_set(
    eval_set: list[dict], holdout: float, seed: int = 42
) -> tuple[list[dict], list[dict]]:
    """Split eval set into train and test sets, stratified by should_trigger."""
    rng = random.Random(seed)
    indexed: list[tuple[int, dict]] = []
    for i, item in enumerate(eval_set):
        item_copy = dict(item)
        item_copy["_original_index"] = int(item_copy.get("_original_index", i))
        indexed.append((item_copy["_original_index"], item_copy))

    trigger = [(i, item) for i, item in indexed if item["should_trigger"]]
    no_trigger = [(i, item) for i, item in indexed if not item["should_trigger"]]
    rng.shuffle(trigger)
    rng.shuffle(no_trigger)

    n_trigger_test = max(1, int(len(trigger) * holdout)) if trigger else 0
    n_no_trigger_test = max(1, int(len(no_trigger) * holdout)) if no_trigger else 0

    if len(trigger) > 1:
        n_trigger_test = min(n_trigger_test, len(trigger) - 1)
    if len(no_trigger) > 1:
        n_no_trigger_test = min(n_no_trigger_test, len(no_trigger) - 1)

    test_indexed = trigger[:n_trigger_test] + no_trigger[:n_no_trigger_test]
    train_indexed = trigger[n_trigger_test:] + no_trigger[n_no_trigger_test:]

    train_set = [item for _, item in sorted(train_indexed, key=lambda x: x[0])]
    test_set = [item for _, item in sorted(test_indexed, key=lambda x: x[0])]
    return train_set, test_set
