"""Eval metadata helpers — loading eval cases, writing metadata, iteration management."""

from __future__ import annotations

import json
from pathlib import Path


_DEFAULT_EVALS_FILENAME = "evals/skill-evals.json"


def _load_eval_cases(
    workspace: Path,
    evals_path: "Path | None",
    iter_dir: "Path | None" = None,
) -> list[dict]:
    """Load eval cases from the provided path or the iteration/workspace default.

    Resolution order:
    1. evals_path (explicit --evals flag)
    2. iter_dir/skill-evals.json  (iteration-local file written by --generate)
    3. workspace/evals/skill-evals.json  (legacy shared location)
    """
    if evals_path is not None:
        candidate = evals_path
    elif iter_dir is not None and (iter_dir / "skill-evals.json").exists():
        candidate = iter_dir / "skill-evals.json"
    else:
        candidate = workspace / _DEFAULT_EVALS_FILENAME
    if not candidate.exists():
        raise FileNotFoundError(
            f"Eval cases not found at {candidate}. "
            f"Create {_DEFAULT_EVALS_FILENAME} in your workspace, pass --evals, or use --generate."
        )
    cases = json.loads(candidate.read_text())
    if not isinstance(cases, list) or not cases:
        raise ValueError(f"Eval cases at {candidate} must be a non-empty JSON array.")
    return cases


def _write_eval_metadata(eval_dir: Path, case: dict, eval_id: "int | str") -> None:
    metadata = {
        "eval_id": eval_id,
        "eval_name": case.get("eval_name", case.get("id", str(eval_id))),
        "prompt": case.get("prompt", ""),
        "assertions": case.get("assertions", case.get("expectations", [])),
    }
    (eval_dir / "eval_metadata.json").write_text(json.dumps(metadata, indent=2))


def _next_iteration(workspace: Path) -> int:
    """Find the next iteration number by scanning existing iteration-N dirs."""
    max_iter = 0
    if workspace.exists():
        for child in workspace.iterdir():
            if child.is_dir() and child.name.startswith("iteration-"):
                try:
                    n = int(child.name.split("-", 1)[1])
                    max_iter = max(max_iter, n)
                except (ValueError, IndexError):
                    pass
    return max_iter + 1
