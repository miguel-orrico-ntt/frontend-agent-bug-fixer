"""Tests for scripts/grading.py."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from scripts.grading import (
    GRADING_JSON_SCHEMA,
    METADATA_FILES,
    TEXT_EXTENSIONS,
    build_grading_prompt,
    grade_run,
    parse_grading,
    read_output_files,
)


# ---------------------------------------------------------------------------
# read_output_files
# ---------------------------------------------------------------------------


class TestReadOutputFiles:
    def test_returns_empty_when_dir_missing(self, tmp_path):
        transcript, summary = read_output_files(tmp_path / "nonexistent")
        assert transcript == ""
        assert "not found" in summary

    def test_reads_transcript(self, tmp_path):
        outputs = tmp_path / "outputs"
        outputs.mkdir()
        (outputs / "transcript.md").write_text("## Hello\n\nWorld")
        transcript, _ = read_output_files(outputs)
        assert "Hello" in transcript
        assert "World" in transcript

    def test_reads_text_files_into_summary(self, tmp_path):
        outputs = tmp_path / "outputs"
        outputs.mkdir()
        (outputs / "result.txt").write_text("some output")
        (outputs / "data.json").write_text('{"key": "val"}')
        _, summary = read_output_files(outputs)
        assert "result.txt" in summary
        assert "some output" in summary
        assert "data.json" in summary

    def test_excludes_metadata_files(self, tmp_path):
        outputs = tmp_path / "outputs"
        outputs.mkdir()
        (outputs / "transcript.md").write_text("transcript content")
        (outputs / "metrics.json").write_text("{}")
        (outputs / "user_notes.md").write_text("notes")
        (outputs / "actual_output.txt").write_text("real")
        _, summary = read_output_files(outputs)
        # metadata files should not appear in summary
        assert "metrics.json" not in summary
        assert "user_notes.md" not in summary
        # but actual output should
        assert "actual_output.txt" in summary

    def test_handles_binary_files(self, tmp_path):
        outputs = tmp_path / "outputs"
        outputs.mkdir()
        (outputs / "image.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)
        _, summary = read_output_files(outputs)
        assert "image.png" in summary
        assert "binary" in summary

    def test_empty_directory(self, tmp_path):
        outputs = tmp_path / "outputs"
        outputs.mkdir()
        transcript, summary = read_output_files(outputs)
        assert transcript == ""
        assert "no output files" in summary


# ---------------------------------------------------------------------------
# build_grading_prompt
# ---------------------------------------------------------------------------


class TestBuildGradingPrompt:
    def test_includes_expectations(self):
        prompt = build_grading_prompt(
            expectations=["File was created", "Output is valid JSON"],
            transcript_text="## Transcript",
            outputs_summary="### file.txt\n\nhello",
            user_notes="",
            grader_instructions="You are a grader.",
        )
        assert "File was created" in prompt
        assert "Output is valid JSON" in prompt

    def test_includes_grader_instructions(self):
        prompt = build_grading_prompt(
            expectations=["A"],
            transcript_text="",
            outputs_summary="",
            user_notes="",
            grader_instructions="CUSTOM GRADER INSTRUCTIONS",
        )
        assert "CUSTOM GRADER INSTRUCTIONS" in prompt

    def test_includes_transcript(self):
        prompt = build_grading_prompt(
            expectations=["A"],
            transcript_text="The agent produced output X.",
            outputs_summary="",
            user_notes="",
            grader_instructions="",
        )
        assert "The agent produced output X." in prompt

    def test_includes_outputs_summary(self):
        prompt = build_grading_prompt(
            expectations=["A"],
            transcript_text="",
            outputs_summary="### result.py\n\nprint('hi')",
            user_notes="",
            grader_instructions="",
        )
        assert "result.py" in prompt

    def test_includes_user_notes_when_present(self):
        prompt = build_grading_prompt(
            expectations=["A"],
            transcript_text="",
            outputs_summary="",
            user_notes="This was a tricky case.",
            grader_instructions="",
        )
        assert "User Notes" in prompt
        assert "This was a tricky case." in prompt

    def test_omits_user_notes_section_when_empty(self):
        prompt = build_grading_prompt(
            expectations=["A"],
            transcript_text="",
            outputs_summary="",
            user_notes="   ",
            grader_instructions="",
        )
        assert "User Notes" not in prompt

    def test_includes_json_schema(self):
        prompt = build_grading_prompt(
            expectations=["A"],
            transcript_text="",
            outputs_summary="",
            user_notes="",
            grader_instructions="",
        )
        assert "pass_rate" in prompt

    def test_empty_expectations_shows_none(self):
        prompt = build_grading_prompt(
            expectations=[],
            transcript_text="",
            outputs_summary="",
            user_notes="",
            grader_instructions="",
        )
        assert "(none)" in prompt


# ---------------------------------------------------------------------------
# parse_grading
# ---------------------------------------------------------------------------


class TestParseGrading:
    def test_parses_tagged_response(self):
        response = """Here is the grading:
<grading>
{
  "expectations": [
    {"text": "Output exists", "passed": true, "evidence": "File found"}
  ],
  "summary": {"passed": 1, "failed": 0, "total": 1, "pass_rate": 1.0},
  "claims": [],
  "user_notes_summary": {"uncertainties": [], "needs_review": [], "workarounds": []},
  "eval_feedback": {"suggestions": [], "overall": "Good"}
}
</grading>"""
        result = parse_grading(response, ["Output exists"])
        assert result["summary"]["passed"] == 1
        assert result["summary"]["pass_rate"] == 1.0
        assert result["expectations"][0]["passed"] is True

    def test_parses_bare_json(self):
        response = """{
  "expectations": [
    {"text": "A", "passed": false, "evidence": "Not found"}
  ],
  "summary": {}
}"""
        result = parse_grading(response, ["A"])
        assert result["expectations"][0]["passed"] is False
        assert result["summary"]["pass_rate"] == 0.0

    def test_recomputes_summary_from_expectations(self):
        response = """<grading>
{
  "expectations": [
    {"text": "A", "passed": true, "evidence": "ok"},
    {"text": "B", "passed": false, "evidence": "nope"},
    {"text": "C", "passed": true, "evidence": "yes"}
  ],
  "summary": {"passed": 0, "failed": 0, "total": 0, "pass_rate": 0}
}
</grading>"""
        result = parse_grading(response, ["A", "B", "C"])
        assert result["summary"]["passed"] == 2
        assert result["summary"]["failed"] == 1
        assert result["summary"]["total"] == 3
        assert result["summary"]["pass_rate"] == pytest.approx(0.6667, abs=0.001)

    def test_fallback_on_invalid_json(self):
        result = parse_grading("this is not json at all", ["X", "Y"])
        assert result["summary"]["passed"] == 0
        assert result["summary"]["failed"] == 2
        assert result["summary"]["pass_rate"] == 0.0
        assert len(result["expectations"]) == 2
        assert all(not e["passed"] for e in result["expectations"])

    def test_fallback_on_empty_response(self):
        result = parse_grading("", ["A"])
        assert result["summary"]["failed"] == 1

    def test_fallback_when_json_lacks_expectations_key(self):
        response = '{"something": "else"}'
        result = parse_grading(response, ["A", "B"])
        assert result["summary"]["failed"] == 2

    def test_handles_whitespace_in_tags(self):
        response = """<grading>

  {
    "expectations": [{"text": "A", "passed": true, "evidence": "ok"}],
    "summary": {}
  }

</grading>"""
        result = parse_grading(response, ["A"])
        assert result["summary"]["passed"] == 1

    def test_fallback_bare_json_ignores_unrelated_objects(self):
        response = (
            'noise {"foo": "bar"} and then '
            '{"expectations": [{"text": "A", "passed": true, "evidence": "ok"}], "summary": {}} trailing'
        )
        result = parse_grading(response, ["A"])
        assert result["summary"]["passed"] == 1


# ---------------------------------------------------------------------------
# grade_run (sync wrapper)
# ---------------------------------------------------------------------------


class TestGradeRun:
    def test_writes_grading_json(self, tmp_path):
        run_dir = tmp_path / "run-1"
        outputs_dir = run_dir / "outputs"
        outputs_dir.mkdir(parents=True)
        (outputs_dir / "transcript.md").write_text("## Done")
        (outputs_dir / "result.txt").write_text("hello")

        grading_response = """<grading>
{
  "expectations": [{"text": "Output exists", "passed": true, "evidence": "result.txt found"}],
  "summary": {"passed": 1, "failed": 0, "total": 1, "pass_rate": 1.0},
  "claims": [],
  "user_notes_summary": {"uncertainties": [], "needs_review": [], "workarounds": []},
  "eval_feedback": {"suggestions": [], "overall": "OK"}
}
</grading>"""
        usage = {"input_tokens": 50, "output_tokens": 100, "reasoning_tokens": 0, "cache_read_tokens": 0, "cache_write_tokens": 0}

        async def mock_call(**kwargs):
            return grading_response, usage

        with patch("scripts.grading.call_copilot_text", side_effect=mock_call):
            result = grade_run(
                expectations=["Output exists"],
                run_dir=run_dir,
                model="test-model",
            )

        assert result["summary"]["passed"] == 1
        grading_path = run_dir / "grading.json"
        assert grading_path.exists()
        on_disk = json.loads(grading_path.read_text())
        assert on_disk["summary"]["pass_rate"] == 1.0

    def test_reads_grader_instructions_from_file(self, tmp_path):
        run_dir = tmp_path / "run-1"
        outputs_dir = run_dir / "outputs"
        outputs_dir.mkdir(parents=True)
        (outputs_dir / "transcript.md").write_text("## T")

        grader_path = tmp_path / "custom-grader.md"
        grader_path.write_text("You are a CUSTOM grader.")

        captured_prompts: list[str] = []
        usage = {"input_tokens": 10, "output_tokens": 20, "reasoning_tokens": 0, "cache_read_tokens": 0, "cache_write_tokens": 0}

        async def capturing_mock(**kwargs):
            captured_prompts.append(kwargs.get("prompt", ""))
            return '<grading>{"expectations": [{"text": "A", "passed": true, "evidence": "ok"}], "summary": {}}</grading>', usage

        with patch("scripts.grading.call_copilot_text", side_effect=capturing_mock):
            grade_run(
                expectations=["A"],
                run_dir=run_dir,
                grader_path=grader_path,
            )

        assert any("CUSTOM grader" in p for p in captured_prompts)

    def test_includes_timing_data_when_present(self, tmp_path):
        run_dir = tmp_path / "run-1"
        outputs_dir = run_dir / "outputs"
        outputs_dir.mkdir(parents=True)
        (outputs_dir / "transcript.md").write_text("## T")
        (run_dir / "timing.json").write_text(json.dumps({"total_duration_seconds": 5.3}))

        usage = {"input_tokens": 10, "output_tokens": 20, "reasoning_tokens": 0, "cache_read_tokens": 0, "cache_write_tokens": 0}

        async def mock_call(**kwargs):
            return '<grading>{"expectations": [{"text": "A", "passed": true, "evidence": "ok"}], "summary": {}}</grading>', usage

        with patch("scripts.grading.call_copilot_text", side_effect=mock_call):
            result = grade_run(expectations=["A"], run_dir=run_dir)

        assert result["timing"]["total_duration_seconds"] == 5.3
        assert "grader_duration_seconds" in result["timing"]
