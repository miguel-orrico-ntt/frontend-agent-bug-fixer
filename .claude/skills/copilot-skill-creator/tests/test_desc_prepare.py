"""Tests for scripts/desc_prepare.py."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts.desc_prepare import run_desc_prepare


def _make_skill_dir(tmp_path: Path, description: str = "Initial description.") -> Path:
    skill_dir = tmp_path / "my-skill"
    skill_dir.mkdir()
    (skill_dir / "SKILL.md").write_text(
        f"---\nname: my-skill\ndescription: {description}\n---\n\n# My Skill\n"
    )
    return skill_dir


class TestRunDescPrepare:
    def test_loads_eval_set_from_path(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        eval_set = [
            {"query": "q1", "should_trigger": True},
            {"query": "q2", "should_trigger": False},
        ]
        eval_set_path = tmp_path / "approved.json"
        eval_set_path.write_text(json.dumps(eval_set))

        with patch("scripts.desc_prepare.generate_eval_queries") as mock_generate:
            result = run_desc_prepare(
                skill_path=skill_dir,
                model="m",
                eval_set_path=eval_set_path,
                skip_review=True,
                use_tui=False,
            )

        mock_generate.assert_not_called()
        assert result == eval_set

    def test_generates_eval_set_when_no_file(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        generated = [
            {"query": "generate this", "should_trigger": True},
            {"query": "not this", "should_trigger": False},
        ]

        with patch("scripts.desc_prepare.generate_eval_queries", return_value=generated) as mock_generate:
            result = run_desc_prepare(
                skill_path=skill_dir,
                model="m",
                count=12,
                skip_review=True,
                use_tui=False,
            )

        mock_generate.assert_called_once()
        assert result == generated

    def test_raises_on_invalid_eval_set_file_shape(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        eval_set_path = tmp_path / "invalid.json"
        eval_set_path.write_text(json.dumps({"query": "q1", "should_trigger": True}))

        with pytest.raises(ValueError, match="JSON array"):
            run_desc_prepare(
                skill_path=skill_dir,
                model="m",
                eval_set_path=eval_set_path,
                skip_review=True,
                use_tui=False,
            )

    def test_review_flow_uses_user_selected_file(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        generated = [{"query": "generated", "should_trigger": True}]
        approved = [{"query": "approved", "should_trigger": False}]
        approved_path = tmp_path / "eval_set.json"
        approved_path.write_text(json.dumps(approved))

        with patch("scripts.desc_prepare.generate_eval_queries", return_value=generated), \
             patch("scripts.desc_prepare.generate_eval_review_html", return_value="<html></html>"), \
             patch("scripts.desc_prepare.webbrowser.open"), \
               patch("scripts.desc_prepare.sys.stdin.isatty", return_value=True), \
             patch("builtins.input", return_value=str(approved_path)):
            result = run_desc_prepare(
                skill_path=skill_dir,
                model="m",
                skip_review=False,
                use_tui=False,
            )

        assert result == approved

    def test_review_flow_non_interactive_stdin_skips_input(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        generated = [{"query": "generated", "should_trigger": True}]

        with patch("scripts.desc_prepare.generate_eval_queries", return_value=generated), \
             patch("scripts.desc_prepare.generate_eval_review_html", return_value="<html></html>"), \
             patch("scripts.desc_prepare.webbrowser.open"), \
             patch("scripts.desc_prepare.sys.stdin.isatty", return_value=False), \
             patch("builtins.input", side_effect=AssertionError("input() should not be called")):
            result = run_desc_prepare(
                skill_path=skill_dir,
                model="m",
                skip_review=False,
                use_tui=False,
            )

        assert result == generated

    def test_resumes_from_existing_default_eval_set(self, tmp_path):
        """If eval-workspace/desc/eval-set.json already exists and no explicit path
        was given, desc_prepare should load it instead of regenerating."""
        skill_dir = _make_skill_dir(tmp_path)
        existing = [
            {"query": "existing q1", "should_trigger": True},
            {"query": "existing q2", "should_trigger": False},
        ]
        default_path = skill_dir / "eval-workspace" / "desc" / "eval-set.json"
        default_path.parent.mkdir(parents=True)
        default_path.write_text(json.dumps(existing))

        with patch("scripts.desc_prepare.generate_eval_queries") as mock_generate:
            result = run_desc_prepare(
                skill_path=skill_dir,
                model="m",
                skip_review=True,
                use_tui=False,
            )

        mock_generate.assert_not_called()
        assert result == existing
