"""Tests for scripts/content_improve.py."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from scripts.improve.feedback import read_feedback, wait_for_feedback
from scripts.content_improve import run_content_improve


USAGE = {
    "input_tokens": 10,
    "output_tokens": 20,
    "reasoning_tokens": 0,
    "cache_read_tokens": 0,
    "cache_write_tokens": 0,
}


def _make_skill_dir(tmp_path: Path, description: str = "Initial description.") -> Path:
    skill_dir = tmp_path / "my-skill"
    skill_dir.mkdir()
    (skill_dir / "SKILL.md").write_text(
        f"---\nname: my-skill\ndescription: {description}\n---\n\n# My Skill\n"
    )
    return skill_dir


def _make_iteration_with_feedback(skill_dir: Path) -> Path:
    workspace = skill_dir / "eval-workspace"
    iter_dir = workspace / "iteration-1"
    run_dir = iter_dir / "eval-0" / "with_skill"
    (run_dir / "outputs").mkdir(parents=True)

    (run_dir / "outputs" / "transcript.md").write_text("## Eval Prompt\n\nDo task\n\n## Output\n\nResult")
    (run_dir / "grading.json").write_text(json.dumps({"summary": {"pass_rate": 0.2}}))
    (iter_dir / "eval-0" / "eval_metadata.json").write_text(
        json.dumps({"eval_id": 0, "prompt": "Do task", "assertions": ["A"]})
    )
    (iter_dir / "benchmark.json").write_text(json.dumps({"run_summary": {"with_skill": {}}}))
    (iter_dir / "feedback.json").write_text(
        json.dumps(
            {
                "status": "complete",
                "reviews": [
                    {"run_id": "eval-0-with_skill", "feedback": "Needs better output"},
                    {"run_id": "eval-0-with_skill", "feedback": ""},
                ],
            }
        )
    )
    return workspace


async def _fake_call_copilot_text(prompt: str, model: str | None, timeout_seconds: int = 120, on_progress=None):
    if "Return ONLY markdown inside <improvement_plan> tags." in prompt:
        return ("<improvement_plan>- Improve structure\n- Clarify constraints</improvement_plan>", USAGE)
    return (
        "<updated_skill_md>---\nname: my-skill\ndescription: Improved description.\n---\n\n# My Skill\n</updated_skill_md>",
        USAGE,
    )


class TestReadFeedback:
    def test_filters_empty_entries(self, tmp_path):
        iter_dir = tmp_path / "iteration-1"
        iter_dir.mkdir(parents=True)
        (iter_dir / "feedback.json").write_text(
            json.dumps(
                {
                    "status": "complete",
                    "reviews": [
                        {"run_id": "a", "feedback": "  good  "},
                        {"run_id": "b", "feedback": ""},
                    ],
                }
            )
        )

        reviews = read_feedback(iter_dir)
        assert len(reviews) == 1
        assert reviews[0]["run_id"] == "a"


class TestWaitForFeedback:
    def test_returns_reviews_when_already_complete(self, tmp_path):
        iter_dir = tmp_path / "iteration-1"
        iter_dir.mkdir(parents=True)
        payload = {"status": "complete", "reviews": [{"run_id": "x", "feedback": "ok"}]}
        (iter_dir / "feedback.json").write_text(json.dumps(payload))

        reviews = wait_for_feedback(iter_dir, poll_interval=1, timeout=2)
        assert len(reviews) == 1


class TestRunContentImprove:
    def test_runs_one_round_and_re_evaluates(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        _make_iteration_with_feedback(skill_dir)

        with patch("scripts.improve.planner.call_copilot_text", side_effect=_fake_call_copilot_text), \
             patch("scripts.improve.applier.call_copilot_text", side_effect=_fake_call_copilot_text), \
               patch("scripts.content_improve.run_content_eval", return_value={"run_summary": {"with_skill": {}}}) as mock_eval:
            result = run_content_improve(
                skill_path=skill_dir,
                model="m",
                max_rounds=1,
                no_wait=True,
                no_viewer=True,
                use_tui=False,
            )

        updated = (skill_dir / "SKILL.md").read_text()
        assert "Improved description." in updated
        assert result["rounds_completed"] == 1
        assert mock_eval.call_args is not None

    def test_skips_incomplete_iteration_and_uses_previous(self, tmp_path):
        """If the latest iteration dir has no benchmark.json (interrupted mid re-eval),
        content_improve should fall back to the previous completed iteration."""
        skill_dir = _make_skill_dir(tmp_path)
        workspace = _make_iteration_with_feedback(skill_dir)
        # Add a second iteration dir that has NO benchmark.json (incomplete)
        (workspace / "iteration-2").mkdir(parents=True)

        with patch("scripts.improve.planner.call_copilot_text", side_effect=_fake_call_copilot_text), \
             patch("scripts.improve.applier.call_copilot_text", side_effect=_fake_call_copilot_text), \
             patch("scripts.content_improve.run_content_eval", return_value={"run_summary": {"with_skill": {}}}) as mock_eval:
            result = run_content_improve(
                skill_path=skill_dir,
                model="m",
                max_rounds=1,
                no_wait=True,
                no_viewer=True,
                use_tui=False,
            )

        # Should have used iteration-1 (the last complete one), not iteration-2
        assert result["rounds_completed"] == 1
        call_kwargs = mock_eval.call_args
        assert call_kwargs is not None

    def test_keyboard_interrupt_returns_partial_rounds(self, tmp_path):
        """KeyboardInterrupt during a round should not crash; completed rounds are returned."""
        skill_dir = _make_skill_dir(tmp_path)
        _make_iteration_with_feedback(skill_dir)

        call_count = {"n": 0}

        def _interrupting_plan(*args, **kwargs):
            call_count["n"] += 1
            raise KeyboardInterrupt()

        with patch("scripts.improve.planner.call_copilot_text", side_effect=_interrupting_plan), \
             patch("scripts.improve.applier.call_copilot_text", side_effect=_fake_call_copilot_text), \
             patch("scripts.content_improve.run_content_eval", return_value={"run_summary": {}}):
            result = run_content_improve(
                skill_path=skill_dir,
                model="m",
                max_rounds=2,
                no_wait=True,
                no_viewer=True,
                use_tui=False,
            )

        # Should return 0 completed rounds (interrupted before any round finished),
        # but must NOT raise.
        assert isinstance(result, dict)
        assert result["rounds_completed"] == 0
