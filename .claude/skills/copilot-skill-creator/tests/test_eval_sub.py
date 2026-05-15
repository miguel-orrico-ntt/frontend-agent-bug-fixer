"""Tests for scripts/eval/ sub-package modules.

Covers execution._make_sandboxed_handler, metadata._next_iteration,
aggregation._load_run_results, _aggregate_results, _aggregate_expectations.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from scripts.eval.execution import _make_sandboxed_handler
from scripts.eval.metadata import _next_iteration
from scripts.eval.aggregation import _aggregate_results, _aggregate_expectations, _load_run_results


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_request(kind_value: str, file_name: str | None = None):
    """Build a minimal PermissionRequest-like object."""
    req = MagicMock()
    req.kind.value = kind_value
    req.file_name = file_name
    return req


def _grading(pass_rate: float = 1.0, passed: int = 2, failed: int = 0, total: int = 2) -> dict:
    return {
        "summary": {"pass_rate": pass_rate, "passed": passed, "failed": failed, "total": total},
        "expectations": [],
        "user_notes_summary": {"uncertainties": [], "needs_review": [], "workarounds": []},
    }


def _write_grading(run_dir: Path, **kwargs) -> None:
    (run_dir / "grading.json").write_text(json.dumps(_grading(**kwargs)))


# ---------------------------------------------------------------------------
# _make_sandboxed_handler
# ---------------------------------------------------------------------------

class TestSandboxedHandler:
    def test_write_inside_allowed_dir_is_approved(self, tmp_path):
        allowed = tmp_path / "outputs"
        allowed.mkdir()
        handler = _make_sandboxed_handler(allowed)

        target_file = allowed / "result.txt"
        target_file.touch()
        request = _make_request("write", str(target_file))
        result = handler(request, {})

        assert result.kind == "approve-once"

    def test_write_outside_allowed_dir_is_rejected(self, tmp_path):
        allowed = tmp_path / "outputs"
        allowed.mkdir()
        outside = tmp_path / "secret.txt"
        outside.touch()
        handler = _make_sandboxed_handler(allowed)

        request = _make_request("write", str(outside))
        result = handler(request, {})

        assert result.kind == "reject"

    def test_shell_request_is_always_rejected(self, tmp_path):
        allowed = tmp_path / "outputs"
        allowed.mkdir()
        handler = _make_sandboxed_handler(allowed)

        request = _make_request("shell")
        result = handler(request, {})

        assert result.kind == "reject"

    def test_read_inside_allowed_dir_is_approved(self, tmp_path):
        allowed = tmp_path / "outputs"
        allowed.mkdir()
        handler = _make_sandboxed_handler(allowed)

        target_file = allowed / "input.txt"
        target_file.write_text("ok")

        request = _make_request("read", str(target_file))
        result = handler(request, {})

        assert result.kind == "approve-once"

    def test_read_outside_allowed_dir_is_rejected(self, tmp_path):
        allowed = tmp_path / "outputs"
        allowed.mkdir()
        outside = tmp_path / "secret.txt"
        outside.write_text("nope")
        handler = _make_sandboxed_handler(allowed)

        request = _make_request("read", str(outside))
        result = handler(request, {})

        assert result.kind == "reject"

    def test_write_with_path_traversal_is_rejected(self, tmp_path):
        allowed = tmp_path / "outputs"
        allowed.mkdir()
        handler = _make_sandboxed_handler(allowed)

        # Path traversal attempt: outputs/../secret
        traversal = tmp_path / "secret.txt"
        traversal.touch()
        request = _make_request("write", str(allowed / ".." / "secret.txt"))
        result = handler(request, {})

        assert result.kind == "reject"

    def test_write_directly_to_allowed_dir_is_approved(self, tmp_path):
        allowed = tmp_path / "outputs"
        allowed.mkdir()
        handler = _make_sandboxed_handler(allowed)

        request = _make_request("write", str(allowed))
        result = handler(request, {})

        assert result.kind == "approve-once"

    def test_unknown_kind_is_approved(self, tmp_path):
        allowed = tmp_path / "outputs"
        allowed.mkdir()
        handler = _make_sandboxed_handler(allowed)

        request = _make_request("network")
        result = handler(request, {})

        assert result.kind == "approve-once"


# ---------------------------------------------------------------------------
# _next_iteration
# ---------------------------------------------------------------------------

class TestNextIteration:
    def test_returns_one_when_workspace_empty(self, tmp_path):
        workspace = tmp_path / "eval-workspace"
        workspace.mkdir()
        assert _next_iteration(workspace) == 1

    def test_returns_one_when_workspace_missing(self, tmp_path):
        assert _next_iteration(tmp_path / "nonexistent") == 1

    def test_returns_max_plus_one(self, tmp_path):
        workspace = tmp_path / "eval-workspace"
        workspace.mkdir()
        (workspace / "iteration-1").mkdir()
        (workspace / "iteration-3").mkdir()
        assert _next_iteration(workspace) == 4

    def test_ignores_non_iteration_dirs(self, tmp_path):
        workspace = tmp_path / "eval-workspace"
        workspace.mkdir()
        (workspace / "iteration-2").mkdir()
        (workspace / "some-other-dir").mkdir()
        (workspace / "results.json").touch()
        assert _next_iteration(workspace) == 3


# ---------------------------------------------------------------------------
# _load_run_results
# ---------------------------------------------------------------------------

class TestLoadRunResults:
    def _make_run_dir(self, benchmark_dir: Path, eval_id: int, config: str, run_num: int) -> Path:
        run_dir = benchmark_dir / "runs" / f"eval-{eval_id}" / config / f"run-{run_num}"
        run_dir.mkdir(parents=True)
        return run_dir

    def test_empty_benchmark_dir_returns_empty(self, tmp_path):
        result = _load_run_results(tmp_path / "nonexistent")
        assert result == {}

    def test_loads_grading_from_run_dir(self, tmp_path):
        run_dir = self._make_run_dir(tmp_path, 0, "with_skill", 1)
        _write_grading(run_dir, pass_rate=0.75, passed=3, failed=1, total=4)

        result = _load_run_results(tmp_path)

        assert "with_skill" in result
        assert len(result["with_skill"]) == 1
        assert result["with_skill"][0]["pass_rate"] == 0.75
        assert result["with_skill"][0]["passed"] == 3

    def test_skips_run_dir_without_grading_json(self, tmp_path):
        run_dir = self._make_run_dir(tmp_path, 0, "with_skill", 1)
        # No grading.json written

        result = _load_run_results(tmp_path)
        assert result.get("with_skill", []) == []

    def test_reads_timing_from_timing_json(self, tmp_path):
        run_dir = self._make_run_dir(tmp_path, 0, "with_skill", 1)
        _write_grading(run_dir)
        (run_dir / "timing.json").write_text(json.dumps({
            "total_duration_seconds": 42.0,
            "total_tokens": 1000,
        }))

        result = _load_run_results(tmp_path)

        assert result["with_skill"][0]["time_seconds"] == 42.0
        assert result["with_skill"][0]["tokens"] == 1000

    def test_reads_timing_from_outputs_subdir(self, tmp_path):
        run_dir = self._make_run_dir(tmp_path, 0, "with_skill", 1)
        _write_grading(run_dir)
        outputs = run_dir / "outputs"
        outputs.mkdir()
        (outputs / "timing.json").write_text(json.dumps({
            "total_duration_seconds": 7.5,
            "total_tokens": 500,
        }))

        result = _load_run_results(tmp_path)

        assert result["with_skill"][0]["time_seconds"] == 7.5

    def test_loads_multiple_configs(self, tmp_path):
        run_dir_skill = self._make_run_dir(tmp_path, 0, "with_skill", 1)
        run_dir_base = self._make_run_dir(tmp_path, 0, "without_skill", 1)
        _write_grading(run_dir_skill, pass_rate=1.0)
        _write_grading(run_dir_base, pass_rate=0.5)

        result = _load_run_results(tmp_path)

        assert "with_skill" in result
        assert "without_skill" in result

    def test_collects_notes_from_user_notes_summary(self, tmp_path):
        run_dir = self._make_run_dir(tmp_path, 0, "with_skill", 1)
        grading = _grading()
        grading["user_notes_summary"] = {
            "uncertainties": ["not sure about X"],
            "needs_review": ["check Y"],
            "workarounds": [],
        }
        (run_dir / "grading.json").write_text(json.dumps(grading))

        result = _load_run_results(tmp_path)

        notes = result["with_skill"][0]["notes"]
        assert "not sure about X" in notes
        assert "check Y" in notes


# ---------------------------------------------------------------------------
# _aggregate_results
# ---------------------------------------------------------------------------

class TestAggregateResults:
    def _run(self, pass_rate: float, time_seconds: float = 1.0, tokens: int = 100) -> dict:
        return {
            "eval_id": 0, "run_number": 1,
            "pass_rate": pass_rate, "time_seconds": time_seconds,
            "tokens": tokens, "output_chars": 0,
            "passed": 1, "failed": 0, "total": 1,
        }

    def test_empty_results_produces_zero_stats(self):
        result = _aggregate_results({"with_skill": []})
        assert result["with_skill"]["pass_rate"]["mean"] == 0.0

    def test_single_config_computes_mean(self):
        runs = [self._run(1.0), self._run(0.5)]
        result = _aggregate_results({"with_skill": runs})
        assert result["with_skill"]["pass_rate"]["mean"] == pytest.approx(0.75)

    def test_two_configs_produce_delta(self):
        primary = [self._run(1.0)]
        baseline = [self._run(0.0)]
        result = _aggregate_results({"with_skill": primary, "without_skill": baseline})
        assert result["delta"]["pass_rate"] == "+1.00"

    def test_delta_primary_and_baseline_labels(self):
        result = _aggregate_results({
            "with_skill": [self._run(0.8)],
            "without_skill": [self._run(0.5)],
        })
        assert result["delta"]["primary"] == "with_skill"
        assert result["delta"]["baseline"] == "without_skill"

    def test_no_configs_returns_only_delta(self):
        result = _aggregate_results({})
        assert result["delta"]["primary"] == ""


# ---------------------------------------------------------------------------
# _aggregate_expectations
# ---------------------------------------------------------------------------

class TestAggregateExpectations:
    def _run_with_exp(self, config: str, texts_passed: list[tuple[str, bool]]) -> tuple[str, dict]:
        expectations = [{"text": t, "passed": p} for t, p in texts_passed]
        return config, {
            "eval_id": 0, "run_number": 1,
            "pass_rate": 1.0, "time_seconds": 0.0,
            "tokens": 0, "output_chars": 0,
            "expectations": expectations,
        }

    def test_basic_aggregation(self):
        cfg, run = self._run_with_exp("with_skill", [("assertion A", True), ("assertion B", False)])
        result = _aggregate_expectations({"with_skill": [run]})
        by_text = {item["text"]: item for item in result}
        assert by_text["assertion A"]["by_config"]["with_skill"]["passed"] == 1
        assert by_text["assertion B"]["by_config"]["with_skill"]["passed"] == 0

    def test_discrimination_index_computed(self):
        _, run_skill = self._run_with_exp("with_skill", [("check X", True)])
        _, run_base = self._run_with_exp("without_skill", [("check X", False)])
        result = _aggregate_expectations({
            "with_skill": [run_skill],
            "without_skill": [run_base],
        })
        item = next(r for r in result if r["text"] == "check X")
        assert item["discrimination_index"] == pytest.approx(1.0)

    def test_skips_items_without_text(self):
        _, run = self._run_with_exp("with_skill", [("", True)])
        result = _aggregate_expectations({"with_skill": [run]})
        assert result == []
