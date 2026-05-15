"""Rich-based TUI progress display for content_eval.

Drop-in replacement for the scrolling stderr log. Falls back gracefully when
rich is unavailable or when stdout/stderr is not a TTY.

Usage
-----
    prog = EvalProgress(cases, configs, num_runs, skill_name, iteration)
    with prog:
        prog.update("eval-0", "with_skill", 1, "running")
        prog.update("eval-0", "with_skill", 1, "done",   "[19:00:01] done eval-0/with_skill/run-1")
        prog.log("[19:00:02] content_eval: aggregating…")
"""

from __future__ import annotations

import sys
import threading
import time
from dataclasses import dataclass, field
from typing import Literal

try:
    from rich import box
    from rich.console import Console, Group
    from rich.live import Live
    from rich.panel import Panel
    from rich.table import Table
    from rich.text import Text

    _HAS_RICH = True
except ImportError:  # pragma: no cover
    _HAS_RICH = False

RunStatus = Literal["pending", "running", "grading", "waiting", "done", "failed", "skipped", "retry", "error"]

# (character, rich style)
_STATUS: dict[str, tuple[str, str]] = {
    "pending": ("○", "dim"),
    "running": ("⟳", "bold yellow"),
    "grading": ("⟳", "bold cyan"),
    "waiting": ("⟳", "bold blue"),
    "done":    ("✓", "bold green"),
    "failed":  ("✗", "bold red"),
    "skipped": ("✓", "dim"),
    "retry":   ("⟳", "yellow"),
    "error":   ("✗", "red"),
}


def _fmt_duration(seconds: float) -> str:
    s = int(seconds)
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    if h:
        return f"{h}h{m:02d}m{sec:02d}s"
    if m:
        return f"{m}m{sec:02d}s"
    return f"{sec}s"


@dataclass
class _RunState:
    status: RunStatus = "pending"


@dataclass
class _EvalState:
    eval_id: str
    prompt: str
    should_trigger: bool
    # config_name → {run_idx → _RunState}
    configs: dict[str, dict[int, _RunState]] = field(default_factory=dict)


class EvalProgress:
    """Thread-safe TUI progress tracker for eval workflows.

    Parameters
    ----------
    cases:
        The list of eval case dicts (same format as skill-evals.json).
    configs:
        Ordered list of config names, e.g. ``["with_skill", "without_skill"]``.
    num_runs:
        Number of runs per config per eval.
    skill_name:
        Display name shown in the panel header.
    iteration:
        Current iteration number.
    title:
        Panel title (shown at the top border). Defaults to "content_eval".
    stages:
        Pipeline stage names.
    enabled:
        Set to False to force plain-text fallback regardless of TTY.
    """

    def __init__(
        self,
        cases: list[dict],
        configs: list[str],
        num_runs: int,
        skill_name: str,
        iteration: int,
        title: str = "content_eval",
        stages: list[str] | None = None,
        model: str | None = None,
        enabled: bool = True,
        on_log: "Callable[[str], None] | None" = None,
    ) -> None:
        self._configs = configs
        self._num_runs = num_runs
        self._skill_name = skill_name
        self._iteration = iteration
        self._title = title
        self._model = model or ""
        self._lock = threading.Lock()
        self._log_lines: list[str] = []
        self._start_time = time.monotonic()
        self._done_count = 0
        self._stage_order = list(stages or [])
        self._stage_status: dict[str, RunStatus] = {
            stage: "pending" for stage in self._stage_order
        }
        self._show_matrix = False
        self._stage_detail = ""

        # Per-stage progress bar state
        self._stage_progress_current = 0
        self._stage_progress_total = 0
        self._stage_progress_start = time.monotonic()

        # Score trend across iterations
        self._score_trend: list[str] = []

        self._evals: list[_EvalState] = []
        self._init_evals(cases, configs, num_runs)

        self._total = len(self._evals) * len(configs) * num_runs

        self._on_log = on_log
        self._use_tui = (
            enabled
            and _HAS_RICH
            and hasattr(sys.stderr, "isatty")
            and sys.stderr.isatty()
        )
        self._live: "Live | None" = None  # noqa: F821

    def _init_evals(self, cases: list[dict], configs: list[str], num_runs: int) -> None:
        """Populate _evals from case dicts."""
        self._evals.clear()
        self._show_trigger_col = any("should_trigger" in c for c in cases)
        for i, case in enumerate(cases):
            eid = str(case.get("eval_id", case.get("id", case.get("query", i))))
            prompt = case.get("prompt", case.get("query", ""))
            should_trigger = case.get("should_trigger", True)
            state = _EvalState(eval_id=eid, prompt=prompt, should_trigger=should_trigger)
            for cfg in configs:
                state.configs[cfg] = {r: _RunState() for r in range(1, num_runs + 1)}
            self._evals.append(state)

    def set_cases(self, cases: list[dict], configs: list[str] | None = None, num_runs: int | None = None) -> None:
        """Reinitialize the eval matrix with new cases (call after generation/load).

        Parameters
        ----------
        cases:  New list of eval case dicts.
        configs: New config list, or None to keep existing.
        num_runs: New runs-per-config, or None to keep existing.
        """
        with self._lock:
            if configs is not None:
                self._configs = configs
            if num_runs is not None:
                self._num_runs = num_runs
            self._init_evals(cases, self._configs, self._num_runs)
            self._total = len(self._evals) * len(self._configs) * self._num_runs
            self._done_count = 0

        if self._live:
            self._live.update(self._render())

    def set_title(self, title: str) -> None:
        """Update the panel title dynamically."""
        with self._lock:
            self._title = title
        if self._live:
            self._live.update(self._render())

    def set_iteration(self, iteration: int) -> None:
        """Update the current iteration number displayed in the header."""
        with self._lock:
            self._iteration = iteration
        if self._live:
            self._live.update(self._render())

    def add_score(self, label: str) -> None:
        """Append an iteration score to the trend line (e.g., '9/12')."""
        with self._lock:
            self._score_trend.append(label)
        if self._live:
            self._live.update(self._render())

    # ------------------------------------------------------------------ #
    # Context-manager protocol
    # ------------------------------------------------------------------ #

    def __enter__(self) -> "EvalProgress":
        self.start()
        return self

    def __exit__(self, *_) -> None:
        self.stop()

    def start(self) -> None:
        if not self._use_tui:
            return
        console = Console(stderr=True, highlight=False)
        self._live = Live(
            self._render(),
            console=console,
            refresh_per_second=4,
            screen=False,
            transient=False,
        )
        self._live.start(refresh=True)

    def stop(self) -> None:
        if self._live:
            self._live.update(self._render())
            self._live.stop()

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #

    def update(
        self,
        eval_id: str,
        config: str,
        run_idx: int,
        status: RunStatus,
        log_msg: str = "",
    ) -> None:
        """Update the status of one (eval, config, run) triple.

        Parameters
        ----------
        eval_id:  Eval identifier string (matches case eval_id/id).
        config:   Config name (``"with_skill"`` or ``"without_skill"``).
        run_idx:  1-based run index.
        status:   New status.
        log_msg:  Optional message appended to the recent-log tail.
        """
        with self._lock:
            for es in self._evals:
                if es.eval_id == eval_id:
                    runs = es.configs.get(config, {})
                    if run_idx in runs:
                        old = runs[run_idx].status
                        runs[run_idx].status = status
                        _terminal = ("done", "skipped", "failed", "error")
                        if status in _terminal and old not in _terminal:
                            self._done_count += 1
                    break
            if log_msg:
                self._log_lines.append(log_msg)
                if len(self._log_lines) > 8:
                    self._log_lines.pop(0)

        if self._live:
            self._live.update(self._render())
        elif log_msg:
            self._fallback_log(log_msg)

    def _fallback_log(self, msg: str) -> None:
        """Emit a log message when the TUI is not active."""
        if self._on_log is not None:
            self._on_log(msg)
        else:
            print(msg, file=sys.stderr, flush=True)

    def log(self, msg: str) -> None:
        """Append a message to the log tail without changing any run status."""
        with self._lock:
            self._log_lines.append(msg)
            if len(self._log_lines) > 8:
                self._log_lines.pop(0)

        if self._live:
            self._live.update(self._render())
        else:
            self._fallback_log(msg)

    def set_stage(self, stage: str, status: RunStatus, log_msg: str = "") -> None:
        """Set pipeline stage status (pending/running/done/failed/...)."""
        with self._lock:
            if stage not in self._stage_status:
                self._stage_order.append(stage)
                self._stage_status[stage] = "pending"
            self._stage_status[stage] = status
            if status == "running":
                # Reset stage progress for the new active stage
                self._stage_progress_current = 0
                self._stage_progress_total = 0
                self._stage_progress_start = time.monotonic()
                self._stage_detail = ""
            if log_msg:
                self._log_lines.append(log_msg)
                if len(self._log_lines) > 8:
                    self._log_lines.pop(0)

        if self._live:
            self._live.update(self._render())
        elif log_msg:
            self._fallback_log(log_msg)

    def set_matrix_visible(self, visible: bool) -> None:
        """Show or hide the eval run matrix in the TUI panel."""
        with self._lock:
            self._show_matrix = visible
            if not visible:
                self._stage_detail = ""
        if self._live:
            self._live.update(self._render())

    def set_stage_detail(self, detail: str) -> None:
        """Set a detail message shown below the progress bar for the current stage."""
        with self._lock:
            self._stage_detail = detail
        if self._live:
            self._live.update(self._render())

    def set_stage_progress(self, current: int, total: int) -> None:
        """Set the progress for the active stage (shown in the progress bar).

        Parameters
        ----------
        current: Number of steps completed so far.
        total:   Total number of steps for this stage.
        """
        with self._lock:
            self._stage_progress_current = current
            self._stage_progress_total = total
        if self._live:
            self._live.update(self._render())

    # ------------------------------------------------------------------ #
    # Rendering
    # ------------------------------------------------------------------ #

    def _render(self) -> Panel:
        with self._lock:
            done = self._done_count
            total = self._total
            elapsed = time.monotonic() - self._start_time
            evals = [
                (
                    es.eval_id,
                    es.prompt,
                    es.should_trigger,
                    {cfg: dict(runs) for cfg, runs in es.configs.items()},
                )
                for es in self._evals
            ]
            log_lines = list(self._log_lines)
            stage_order = list(self._stage_order)
            stage_status = dict(self._stage_status)
            show_matrix = self._show_matrix
            stage_detail = self._stage_detail
            model = self._model
            stage_cur = self._stage_progress_current
            stage_tot = self._stage_progress_total
            stage_start = self._stage_progress_start
            score_trend = list(self._score_trend)

        # --- header row -----------------------------------------------
        header = Text()
        header.append(f" {self._skill_name} ", style="bold cyan")
        if stage_tot > 0:
            header.append(f"iter {self._iteration}/{stage_tot}", style="dim")
        else:
            header.append(f"iter {self._iteration}", style="dim")
        if model:
            header.append(f"  model: ", style="dim")
            header.append(model, style="bold magenta")

        # --- pipeline stages ------------------------------------------
        stage_text = Text()
        if stage_order:
            for i, stage in enumerate(stage_order, start=1):
                if i > 1:
                    stage_text.append("  ")
                status = stage_status.get(stage, "pending")
                char, style = _STATUS.get(status, ("?", "dim"))
                stage_text.append(f"{i}. ", style="dim")
                stage_text.append(f"{char} {stage}", style=style)

        # --- progress bar ---------------------------------------------
        # Use matrix run counts when matrix is visible, otherwise stage progress
        if show_matrix:
            bar_done = done
            bar_total = total
            bar_elapsed = elapsed
        else:
            bar_done = stage_cur
            bar_total = stage_tot
            bar_elapsed = time.monotonic() - stage_start

        bar_full = 32
        if bar_total > 0:
            pct = bar_done / bar_total
            filled = int(bar_full * pct)
        else:
            # Indeterminate: show animated pulse
            tick = int(bar_elapsed * 2) % bar_full
            filled = 0
            pct = 0.0

        bar = "█" * filled + "░" * (bar_full - filled)
        bar_elapsed_str = _fmt_duration(bar_elapsed)
        eta_str = ""
        if 0 < bar_done < bar_total:
            eta_str = f"  ETA ~{_fmt_duration(bar_elapsed / bar_done * (bar_total - bar_done))}"

        progress_text = Text()
        progress_text.append(f"[{bar}]", style="green")
        if bar_total > 0:
            progress_text.append(f"  {bar_done}/{bar_total}  ", style="bold white")
        else:
            progress_text.append(f"  ", style="bold white")
        progress_text.append(f"{bar_elapsed_str}{eta_str}", style="dim")

        # --- eval status table ----------------------------------------
        table = None
        if show_matrix:
            table = Table(
                box=box.SIMPLE,
                show_header=True,
                header_style="bold dim",
                padding=(0, 1),
                show_edge=False,
            )
            table.add_column("eval", style="dim", width=6, no_wrap=True)
            table.add_column("prompt", width=42, no_wrap=True)
            show_trigger_col = self._show_trigger_col
            if show_trigger_col:
                table.add_column("expect", width=3, no_wrap=True)
            for cfg in self._configs:
                col_label = "with_skill" if cfg == "with_skill" else "baseline"
                table.add_column(col_label, width=max(self._num_runs * 2, len(col_label)), no_wrap=True)

            # Show all eval rows
            for idx, (eid, prompt, should_trigger, cfg_runs) in enumerate(evals):
                row: list = [eid, (prompt[:40] + "…") if len(prompt) > 40 else prompt]
                if show_trigger_col:
                    row.append(Text("●", style="green") if should_trigger else Text("●", style="red"))
                for cfg in self._configs:
                    runs_text = Text()
                    for ri in range(1, self._num_runs + 1):
                        state = cfg_runs.get(cfg, {}).get(ri, _RunState())
                        char, style = _STATUS.get(state.status, ("?", "dim"))
                        if ri > 1:
                            runs_text.append(" ")
                        runs_text.append(char, style=style)
                    row.append(runs_text)
                table.add_row(*row)

        # --- recent log (separated) -----------------------------------
        log_text = Text(style="dim")
        for line in log_lines:
            log_text.append(line + "\n")

        # --- assemble layout ------------------------------------------
        parts = [header]
        if stage_order:
            parts.append(stage_text)
        if score_trend:
            trend_text = Text()
            trend_text.append("scores: ", style="dim")
            for i, score in enumerate(score_trend):
                if i > 0:
                    trend_text.append(" → ", style="dim")
                trend_text.append(score, style="bold white")
            parts.append(trend_text)
        parts.append(progress_text)
        if table is not None:
            parts.append(table)
        elif stage_detail:
            parts.append(Text(stage_detail, style="dim italic"))
        # separator
        parts.append(Text("─" * 60, style="dim"))
        parts.append(log_text)

        return Panel(
            Group(*parts),
            title=f"[bold]{self._title}[/bold]",
            subtitle="[dim]ctrl+c to stop[/dim]",
            border_style="dim",
            padding=(0, 1),
        )
