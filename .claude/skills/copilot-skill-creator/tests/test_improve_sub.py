"""Tests for scripts/improve/ sub-package modules.

Covers context._build_run_map / load_run_context, planner._trim,
applier.apply_skill_edits, and additional feedback edge-cases.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts.improve.context import _build_run_map, load_run_context
from scripts.improve.planner import _trim
from scripts.improve.feedback import read_feedback, wait_for_feedback


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_run_dir(iter_dir: Path, eval_id: int, config: str, run: int | None = None) -> Path:
    """Create a properly nested run directory inside an iteration dir."""
    cfg_dir = iter_dir / f"eval-{eval_id}" / config
    if run is not None:
        run_dir = cfg_dir / f"run-{run}"
    else:
        run_dir = cfg_dir
    (run_dir / "outputs").mkdir(parents=True)
    return run_dir


def _make_skill_dir(tmp_path: Path) -> Path:
    skill_dir = tmp_path / "my-skill"
    skill_dir.mkdir()
    (skill_dir / "SKILL.md").write_text(
        "---\nname: my-skill\ndescription: A skill.\n---\n# My Skill\n"
    )
    return skill_dir


USAGE = {"input_tokens": 5, "output_tokens": 10, "reasoning_tokens": 0,
         "cache_read_tokens": 0, "cache_write_tokens": 0}


# ---------------------------------------------------------------------------
# _trim
# ---------------------------------------------------------------------------

class TestTrim:
    def test_short_text_unchanged(self):
        assert _trim("hello", 100) == "hello"

    def test_text_at_limit_unchanged(self):
        s = "x" * 1200
        assert _trim(s) == s

    def test_long_text_truncated(self):
        s = "a" * 1300
        result = _trim(s)
        assert len(result) < 1300
        assert "truncated" in result

    def test_custom_limit(self):
        s = "a" * 50
        result = _trim(s, limit=20)
        assert "truncated" in result
        assert result.startswith("a" * 20)


# ---------------------------------------------------------------------------
# _build_run_map
# ---------------------------------------------------------------------------

class TestBuildRunMap:
    def test_empty_iteration_dir_returns_empty(self, tmp_path):
        iter_dir = tmp_path / "iteration-1"
        iter_dir.mkdir()
        run_map = _build_run_map(iter_dir)
        assert run_map == {}

    def test_maps_flat_config_dir(self, tmp_path):
        iter_dir = tmp_path / "iteration-1"
        run_dir = _make_run_dir(iter_dir, 0, "with_skill")

        run_map = _build_run_map(iter_dir)

        assert "eval-0-with_skill" in run_map
        assert run_map["eval-0-with_skill"] == run_dir

    def test_maps_nested_run_dirs(self, tmp_path):
        iter_dir = tmp_path / "iteration-1"
        run_dir = _make_run_dir(iter_dir, 0, "with_skill", run=1)

        run_map = _build_run_map(iter_dir)

        assert "eval-0-with_skill-run-1" in run_map
        assert run_map["eval-0-with_skill-run-1"] == run_dir

    def test_maps_multiple_configs_and_evals(self, tmp_path):
        iter_dir = tmp_path / "iteration-1"
        _make_run_dir(iter_dir, 0, "with_skill")
        _make_run_dir(iter_dir, 0, "without_skill")
        _make_run_dir(iter_dir, 1, "with_skill")

        run_map = _build_run_map(iter_dir)

        assert len(run_map) == 3


# ---------------------------------------------------------------------------
# load_run_context
# ---------------------------------------------------------------------------

class TestLoadRunContext:
    def test_returns_empty_for_empty_reviews(self, tmp_path):
        iter_dir = tmp_path / "iteration-1"
        iter_dir.mkdir()
        result = load_run_context(iter_dir, [])
        assert result == []

    def test_skips_review_with_empty_feedback(self, tmp_path):
        iter_dir = tmp_path / "iteration-1"
        run_dir = _make_run_dir(iter_dir, 0, "with_skill")
        reviews = [{"run_id": "eval-0-with_skill", "feedback": "  "}]
        result = load_run_context(iter_dir, reviews)
        assert result == []

    def test_marks_missing_run_id(self, tmp_path):
        iter_dir = tmp_path / "iteration-1"
        iter_dir.mkdir()
        reviews = [{"run_id": "nonexistent-run", "feedback": "bad output"}]
        result = load_run_context(iter_dir, reviews)
        assert len(result) == 1
        assert result[0]["missing"] is True
        assert result[0]["run_id"] == "nonexistent-run"

    def test_loads_transcript_from_outputs(self, tmp_path):
        iter_dir = tmp_path / "iteration-1"
        run_dir = _make_run_dir(iter_dir, 0, "with_skill")
        (run_dir / "outputs" / "transcript.md").write_text("## Done\n\nResult text")
        (run_dir / "grading.json").write_text(json.dumps({"summary": {"pass_rate": 0.5}}))

        reviews = [{"run_id": "eval-0-with_skill", "feedback": "needs improvement"}]
        result = load_run_context(iter_dir, reviews)

        assert len(result) == 1
        assert result[0]["missing"] is False
        assert "Result text" in result[0]["transcript"]

    def test_loads_grading_data(self, tmp_path):
        iter_dir = tmp_path / "iteration-1"
        run_dir = _make_run_dir(iter_dir, 0, "with_skill")
        (run_dir / "grading.json").write_text(json.dumps({"summary": {"pass_rate": 0.25}}))

        reviews = [{"run_id": "eval-0-with_skill", "feedback": "needs work"}]
        result = load_run_context(iter_dir, reviews)

        assert result[0]["grading"]["summary"]["pass_rate"] == 0.25

    def test_loads_eval_metadata_from_parent(self, tmp_path):
        iter_dir = tmp_path / "iteration-1"
        run_dir = _make_run_dir(iter_dir, 0, "with_skill")
        (iter_dir / "eval-0" / "eval_metadata.json").write_text(
            json.dumps({"eval_id": 0, "prompt": "Do task X", "assertions": ["A"]})
        )
        (run_dir / "grading.json").write_text(json.dumps({"summary": {}}))

        reviews = [{"run_id": "eval-0-with_skill", "feedback": "ok"}]
        result = load_run_context(iter_dir, reviews)

        assert result[0]["metadata"]["prompt"] == "Do task X"


# ---------------------------------------------------------------------------
# apply_skill_edits (unit: mock call_copilot_text)
# ---------------------------------------------------------------------------

class TestApplySkillEdits:
    def test_writes_updated_skill_md(self, tmp_path):
        from scripts.improve.applier import apply_skill_edits

        skill_dir = _make_skill_dir(tmp_path)
        updated_content = "---\nname: my-skill\ndescription: Updated.\n---\n# My Skill\n"

        async def _fake(prompt, model, timeout_seconds=120, on_progress=None):
            return (f"<updated_skill_md>{updated_content}</updated_skill_md>", USAGE)

        with patch("scripts.improve.applier.call_copilot_text", side_effect=_fake):
            apply_skill_edits(skill_dir, "- Improve clarity", model="m")

        assert "Updated." in (skill_dir / "SKILL.md").read_text()

    def test_creates_bak_file(self, tmp_path):
        from scripts.improve.applier import apply_skill_edits

        skill_dir = _make_skill_dir(tmp_path)
        original = (skill_dir / "SKILL.md").read_text()
        updated_content = "---\nname: my-skill\ndescription: New.\n---\n# My Skill\n"

        async def _fake(prompt, model, timeout_seconds=120, on_progress=None):
            return (f"<updated_skill_md>{updated_content}</updated_skill_md>", USAGE)

        with patch("scripts.improve.applier.call_copilot_text", side_effect=_fake):
            apply_skill_edits(skill_dir, "- Fix", model="m")

        assert (skill_dir / "SKILL.md.bak").read_text() == original

    def test_raises_when_model_returns_invalid_content(self, tmp_path):
        from scripts.improve.applier import apply_skill_edits

        skill_dir = _make_skill_dir(tmp_path)

        async def _fake(prompt, model, timeout_seconds=120, on_progress=None):
            return ("<updated_skill_md>no frontmatter here</updated_skill_md>", USAGE)

        with patch("scripts.improve.applier.call_copilot_text", side_effect=_fake):
            with pytest.raises(ValueError, match="invalid"):
                apply_skill_edits(skill_dir, "- Improve", model="m")

    def test_second_apply_keeps_original_backup_and_rotates(self, tmp_path):
        from scripts.improve.applier import apply_skill_edits

        skill_dir = _make_skill_dir(tmp_path)
        original = (skill_dir / "SKILL.md").read_text()
        first_update = "---\nname: my-skill\ndescription: First update.\n---\n# My Skill\n"
        second_update = "---\nname: my-skill\ndescription: Second update.\n---\n# My Skill\n"

        responses = [
            (f"<updated_skill_md>{first_update}</updated_skill_md>", USAGE),
            (f"<updated_skill_md>{second_update}</updated_skill_md>", USAGE),
        ]

        async def _fake(prompt, model, timeout_seconds=120, on_progress=None):
            return responses.pop(0)

        with patch("scripts.improve.applier.call_copilot_text", side_effect=_fake):
            apply_skill_edits(skill_dir, "- Round 1", model="m")
            apply_skill_edits(skill_dir, "- Round 2", model="m")

        assert (skill_dir / "SKILL.md.bak").read_text() == original
        assert (skill_dir / "SKILL.md.bak.1").read_text().strip() == first_update.strip()


# ---------------------------------------------------------------------------
# read_feedback – additional edge cases
# ---------------------------------------------------------------------------

class TestReadFeedbackEdgeCases:
    def test_returns_empty_when_no_file(self, tmp_path):
        result = read_feedback(tmp_path / "nonexistent")
        assert result == []

    def test_returns_empty_on_malformed_json(self, tmp_path):
        iter_dir = tmp_path / "iteration-1"
        iter_dir.mkdir()
        (iter_dir / "feedback.json").write_text('{"status": "complete", "reviews": [}')
        result = read_feedback(iter_dir)
        assert result == []

    def test_returns_empty_when_reviews_is_not_list(self, tmp_path):
        iter_dir = tmp_path / "iteration-1"
        iter_dir.mkdir()
        (iter_dir / "feedback.json").write_text(
            json.dumps({"status": "complete", "reviews": "not-a-list"})
        )
        result = read_feedback(iter_dir)
        assert result == []

    def test_skips_non_dict_entries(self, tmp_path):
        iter_dir = tmp_path / "iteration-1"
        iter_dir.mkdir()
        (iter_dir / "feedback.json").write_text(
            json.dumps({"status": "complete", "reviews": ["string-not-dict", {"run_id": "a", "feedback": "ok"}]})
        )
        result = read_feedback(iter_dir)
        assert len(result) == 1
        assert result[0]["run_id"] == "a"


# ---------------------------------------------------------------------------
# wait_for_feedback – timeout
# ---------------------------------------------------------------------------

class TestWaitForFeedbackTimeout:
    def test_raises_timeout_when_file_never_appears(self, tmp_path):
        iter_dir = tmp_path / "iteration-1"
        iter_dir.mkdir()
        with pytest.raises(TimeoutError):
            wait_for_feedback(iter_dir, poll_interval=1, timeout=1)
