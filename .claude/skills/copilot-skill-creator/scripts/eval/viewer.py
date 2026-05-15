"""Eval viewer launcher — generates static HTML report and opens it in the browser."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Callable


_VIEWER_SCRIPT = Path(__file__).parent.parent.parent / "eval-viewer" / "generate_review.py"

ProgressCallback = Callable[[str], None]


def _launch_viewer(
    iter_dir: Path,
    skill_name: str,
    benchmark_path: Path,
    previous_workspace: "Path | None",
    static_path: "Path | None",
    verbose: bool,
    on_log: "ProgressCallback | None" = None,
    skill_path: "Path | None" = None,
) -> "Path | None":
    """Generate a static HTML report and open it in the browser. Returns report path."""
    if not _VIEWER_SCRIPT.exists():
        if on_log is not None:
            on_log(f"Warning: viewer script not found at {_VIEWER_SCRIPT}")
        else:
            print(f"Warning: viewer script not found at {_VIEWER_SCRIPT}", file=sys.stderr)
        return None

    report_path = static_path or (iter_dir / "report.html")
    cmd = [
        sys.executable, str(_VIEWER_SCRIPT),
        str(iter_dir),
        "--skill-name", skill_name,
        "--benchmark", str(benchmark_path),
        "--static", str(report_path),
    ]
    if previous_workspace:
        cmd += ["--previous-workspace", str(previous_workspace)]
    if skill_path:
        skill_md = skill_path / "SKILL.md"
        if skill_md.exists():
            cmd += ["--skill-path", str(skill_md)]

    result = subprocess.run(cmd, check=False, capture_output=True, text=True)
    if result.returncode != 0:
        err = (result.stderr or result.stdout or "").strip()
        warn = (
            f"Warning: viewer generation failed with exit code {result.returncode}"
            + (f": {err[:400]}" if err else "")
        )
        if on_log is not None:
            on_log(warn)
        else:
            print(warn, file=sys.stderr)
        return None

    if not report_path.exists():
        warn = f"Warning: viewer did not create report at {report_path}"
        if on_log is not None:
            on_log(warn)
        else:
            print(warn, file=sys.stderr)
        return None

    msg = f"Report: {report_path.resolve().as_uri()}"
    if on_log is not None:
        on_log(msg)
    else:
        print(msg, file=sys.stderr)

    try:
        import threading
        import webbrowser
        threading.Thread(
            target=webbrowser.open,
            args=(report_path.resolve().as_uri(),),
            daemon=True,
        ).start()
    except Exception:
        pass
    return report_path
