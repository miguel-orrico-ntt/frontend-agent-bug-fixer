#!/usr/bin/env python3
"""Compatibility CLI wrapper for the importable review generator module."""

from __future__ import annotations

import sys
from pathlib import Path


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))

    from scripts.report.generate_review import main as _main

    _main()


if __name__ == "__main__":
    main()
