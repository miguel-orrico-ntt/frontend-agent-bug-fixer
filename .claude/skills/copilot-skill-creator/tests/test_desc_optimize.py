"""Tests for scripts/desc_optimize.py."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts.desc_optimize import run_desc_optimize


def _make_skill_dir(tmp_path: Path, description: str = "Initial description.") -> Path:
    skill_dir = tmp_path / "my-skill"
    skill_dir.mkdir()
    (skill_dir / "SKILL.md").write_text(
        f"---\nname: my-skill\ndescription: {description}\n---\n\n# My Skill\n"
    )
    return skill_dir


def _fake_run_loop(eval_set, skill_path, **kwargs) -> dict:
    return {
        "exit_reason": "all_passed (iteration 1)",
        "original_description": "Initial description.",
        "best_description": "Improved description.",
        "best_score": "2/2",
        "best_train_score": "2/2",
        "best_test_score": None,
        "final_description": "Improved description.",
        "iterations_run": 1,
        "holdout": 0.4,
        "train_size": len(eval_set),
        "test_size": 0,
        "history": [],
    }


class TestRunDescOptimize:
    def test_reads_eval_set_from_file_and_applies(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        eval_set = [
            {"query": "q1", "should_trigger": True},
            {"query": "q2", "should_trigger": False},
        ]
        eval_set_path = tmp_path / "eval_set.json"
        eval_set_path.write_text(json.dumps(eval_set))

        with patch("scripts.desc_optimize.run_loop", side_effect=_fake_run_loop):
            results = run_desc_optimize(
                skill_path=skill_dir,
                model="m",
                eval_set_path=eval_set_path,
                no_apply=False,
                use_tui=False,
            )

        content = (skill_dir / "SKILL.md").read_text()
        assert "Improved description." in content
        assert results.get("applied_description") == "Improved description."

    def test_no_apply_preserves_skill_md(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        original = (skill_dir / "SKILL.md").read_text()
        eval_set = [{"query": "q", "should_trigger": True}]

        with patch("scripts.desc_optimize.run_loop", side_effect=_fake_run_loop):
            run_desc_optimize(
                skill_path=skill_dir,
                model="m",
                eval_set=eval_set,
                no_apply=True,
                use_tui=False,
            )

        assert (skill_dir / "SKILL.md").read_text() == original

    def test_raises_on_invalid_eval_set_file_shape(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        eval_set_path = tmp_path / "invalid.json"
        eval_set_path.write_text(json.dumps({"query": "q", "should_trigger": True}))

        with pytest.raises(ValueError, match="JSON array"):
            run_desc_optimize(
                skill_path=skill_dir,
                model="m",
                eval_set_path=eval_set_path,
                use_tui=False,
            )

    def test_requires_eval_set_or_path(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        with pytest.raises(ValueError):
            run_desc_optimize(
                skill_path=skill_dir,
                model="m",
                eval_set=None,
                eval_set_path=None,
                use_tui=False,
            )

    def test_keyboard_interrupt_returns_partial_results_from_checkpoint(self, tmp_path):
        """If run_loop raises KeyboardInterrupt and a checkpoint exists, the call
        should return partial results instead of propagating the exception."""
        skill_dir = _make_skill_dir(tmp_path)
        eval_set = [{"query": "q", "should_trigger": True}]

        # Write a checkpoint that looks like one iteration completed
        checkpoint_path = skill_dir / "eval-workspace" / "desc" / "loop-checkpoint.json"
        checkpoint_path.parent.mkdir(parents=True)
        checkpoint_path.write_text(json.dumps({
            "iterations_completed": 1,
            "current_description": "Improved description.",
            "history": [{
                "iteration": 1,
                "description": "Initial description.",
                "train_passed": 1,
                "train_failed": 0,
                "train_total": 1,
                "train_results": [],
            }],
            "best_train_score_so_far": 1,
            "stale_iterations": 0,
        }))

        def _interrupting_loop(*args, **kwargs):
            raise KeyboardInterrupt()

        with patch("scripts.desc_optimize.run_loop", side_effect=_interrupting_loop):
            results = run_desc_optimize(
                skill_path=skill_dir,
                model="m",
                eval_set=eval_set,
                no_apply=True,
                use_tui=False,
            )

        assert isinstance(results, dict)
        assert results.get("exit_reason") == "interrupted"
        assert results.get("best_description") == "Initial description."

    def test_keyboard_interrupt_with_no_checkpoint_returns_empty(self, tmp_path):
        """If run_loop raises KeyboardInterrupt and there is no checkpoint,
        the call should return an empty dict."""
        skill_dir = _make_skill_dir(tmp_path)
        eval_set = [{"query": "q", "should_trigger": True}]

        def _interrupting_loop(*args, **kwargs):
            raise KeyboardInterrupt()

        with patch("scripts.desc_optimize.run_loop", side_effect=_interrupting_loop):
            results = run_desc_optimize(
                skill_path=skill_dir,
                model="m",
                eval_set=eval_set,
                no_apply=True,
                use_tui=False,
            )

        assert results == {}
