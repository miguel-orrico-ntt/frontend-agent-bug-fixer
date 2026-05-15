#!/usr/bin/env python3
"""CLI wrapper to grade one content-eval run.

Delegates grading behavior to scripts.grading so parsing, prompt construction,
and SDK session handling stay in one place.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from scripts.grading import grade_run


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Grade a single content-eval run via the Copilot SDK"
    )
    parser.add_argument(
        "--expectations", required=True,
        help='JSON array of expectation strings, e.g. "[\"Output contains X\"]"',
    )
    parser.add_argument(
        "--run-dir", required=True, type=Path,
        help="Run directory containing outputs/ subdir and timing.json",
    )
    parser.add_argument("--model", default=None, help="Copilot model override")
    parser.add_argument(
        "--grader-path", type=Path, default=None,
        help="Path to grader.md (default: agents/grader.md relative to skill root)",
    )
    parser.add_argument("--timeout", type=int, default=180, help="Session timeout in seconds")
    parser.add_argument("--verbose", action="store_true", help="Print summary to stderr")
    args = parser.parse_args()

    try:
        expectations = json.loads(args.expectations)
        if not isinstance(expectations, list):
            raise ValueError("expectations must be a JSON array")
    except (json.JSONDecodeError, ValueError) as exc:
        print(f"Error parsing --expectations: {exc}", file=sys.stderr)
        sys.exit(1)

    grading = grade_run(
        expectations=expectations,
        run_dir=args.run_dir,
        model=args.model,
        grader_path=args.grader_path,
        timeout=args.timeout,
    )

    if args.verbose:
        summary = grading.get("summary", {})
        print(
            f"Graded: {summary.get('passed', 0)}/{summary.get('total', 0)} passed "
            f"({summary.get('pass_rate', 0.0):.0%})",
            file=sys.stderr,
        )

    print(json.dumps(grading, indent=2))


if __name__ == "__main__":
    main()
