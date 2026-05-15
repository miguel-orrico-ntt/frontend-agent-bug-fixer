"""Tests for scripts/content_eval.py.

content_run.run_test_case and content_grade.grade_run are mocked throughout
so no real Copilot CLI is needed.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from scripts.eval.metadata import _load_eval_cases, _write_eval_metadata
from scripts.eval.generation import _parse_generated_cases, _build_generation_prompt
from scripts.content_eval import run_content_eval


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

class _MockClient:
    """Minimal async-compatible CopilotClient stub."""
    async def start(self) -> None:
        pass

    async def stop(self) -> None:
        pass


def _make_skill_dir(tmp_path: Path, name: str = "my-skill") -> Path:
    skill_dir = tmp_path / name
    skill_dir.mkdir()
    (skill_dir / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: A test skill.\n---\n# {name}\n"
    )
    return skill_dir


def _make_evals_file(tmp_path: Path, cases: list[dict] | None = None) -> Path:
    if cases is None:
        cases = [
            {"eval_id": 0, "prompt": "Do task A.", "assertions": ["Output is not empty."]},
            {"eval_id": 1, "prompt": "Do task B.", "assertions": ["File was created."]},
        ]
    evals_dir = tmp_path / "evals"
    evals_dir.mkdir(exist_ok=True)
    path = evals_dir / "skill-evals.json"
    path.write_text(json.dumps(cases))
    return path


async def _fake_run_test_case_async(client, prompt, skill_path, run_dir, model, timeout, on_progress=None):
    """Async stub that creates outputs/ and timing.json in run_dir."""
    (run_dir / "outputs").mkdir(parents=True, exist_ok=True)
    (run_dir / "outputs" / "transcript.md").write_text("## Done")
    timing = {"total_tokens": 100, "duration_ms": 1000, "total_duration_seconds": 1.0}
    (run_dir / "timing.json").write_text(json.dumps(timing))
    return timing


async def _fake_grade_run_async(client, expectations, run_dir, model=None, timeout=180, on_progress=None):
    """Async stub that writes a passing grading.json."""
    exp = [{"text": e, "passed": True, "evidence": "stub"} for e in expectations]
    n = len(exp)
    grading = {
        "expectations": exp,
        "summary": {"passed": n, "failed": 0, "total": n, "pass_rate": 1.0},
        "claims": [],
        "user_notes_summary": {"uncertainties": [], "needs_review": [], "workarounds": []},
        "eval_feedback": {"suggestions": [], "overall": "OK"},
    }
    (run_dir / "grading.json").write_text(json.dumps(grading))
    return grading


# ---------------------------------------------------------------------------
# _load_eval_cases
# ---------------------------------------------------------------------------

class TestLoadEvalCases:
    def test_loads_from_default_location(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        evals_dir = skill_dir / "evals"
        evals_dir.mkdir()
        cases = [{"eval_id": 0, "prompt": "hi", "assertions": []}]
        (evals_dir / "skill-evals.json").write_text(json.dumps(cases))

        result = _load_eval_cases(skill_dir, evals_path=None, iter_dir=None)
        assert result == cases

    def test_loads_from_iter_dir_before_workspace_default(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        # Both locations exist — iter_dir/skill-evals.json should win
        iter_dir = tmp_path / "iter"
        iter_dir.mkdir()
        iter_cases = [{"eval_id": 0, "prompt": "from-iter", "assertions": []}]
        (iter_dir / "skill-evals.json").write_text(json.dumps(iter_cases))
        workspace_evals = skill_dir / "evals"
        workspace_evals.mkdir()
        workspace_cases = [{"eval_id": 0, "prompt": "from-workspace", "assertions": []}]
        (workspace_evals / "skill-evals.json").write_text(json.dumps(workspace_cases))

        result = _load_eval_cases(skill_dir, evals_path=None, iter_dir=iter_dir)
        assert result == iter_cases

    def test_loads_from_explicit_path(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        explicit_path = tmp_path / "my-evals.json"
        cases = [{"eval_id": 0, "prompt": "explicit", "assertions": []}]
        explicit_path.write_text(json.dumps(cases))

        result = _load_eval_cases(skill_dir, evals_path=explicit_path, iter_dir=None)
        assert result == cases

    def test_raises_when_file_missing(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        with pytest.raises(FileNotFoundError):
            _load_eval_cases(skill_dir, evals_path=None, iter_dir=None)

    def test_raises_on_empty_list(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        evals_dir = skill_dir / "evals"
        evals_dir.mkdir()
        (evals_dir / "skill-evals.json").write_text("[]")
        with pytest.raises(ValueError, match="non-empty"):
            _load_eval_cases(skill_dir, evals_path=None, iter_dir=None)


# ---------------------------------------------------------------------------
# _write_eval_metadata
# ---------------------------------------------------------------------------

class TestWriteEvalMetadata:
    def test_writes_metadata_json(self, tmp_path):
        eval_dir = tmp_path / "eval-0"
        eval_dir.mkdir()
        case = {"prompt": "Do the thing.", "assertions": ["A", "B"]}
        _write_eval_metadata(eval_dir, case, eval_id=0)

        data = json.loads((eval_dir / "eval_metadata.json").read_text())
        assert data["eval_id"] == 0
        assert data["prompt"] == "Do the thing."
        assert data["assertions"] == ["A", "B"]

    def test_uses_expectations_key_as_fallback(self, tmp_path):
        eval_dir = tmp_path / "eval-1"
        eval_dir.mkdir()
        case = {"prompt": "X", "expectations": ["E1"]}
        _write_eval_metadata(eval_dir, case, eval_id=1)
        data = json.loads((eval_dir / "eval_metadata.json").read_text())
        assert data["assertions"] == ["E1"]


# ---------------------------------------------------------------------------
# run_content_eval
# ---------------------------------------------------------------------------

class TestRunContentEval:
    def _patch(self):
        return [
            patch("scripts.content_eval.CopilotClient", return_value=_MockClient()),
            patch("scripts.content_eval._run_test_case_async", side_effect=_fake_run_test_case_async),
            patch("scripts.content_eval._grade_run_async", side_effect=_fake_grade_run_async),
        ]

    def test_creates_iteration_directory(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        evals_path = _make_evals_file(tmp_path)

        with patch("scripts.content_eval.CopilotClient", return_value=_MockClient()), \
             patch("scripts.content_eval._run_test_case_async", side_effect=_fake_run_test_case_async), \
             patch("scripts.content_eval._grade_run_async", side_effect=_fake_grade_run_async):
            run_content_eval(
                skill_path=skill_dir,
                evals_path=evals_path,
                skip_baseline=True,
                skip_interpret=True,
            )

        assert (skill_dir / "eval-workspace" / "iteration-1").is_dir()

    def test_creates_eval_dirs_for_each_case(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        evals_path = _make_evals_file(tmp_path)

        with patch("scripts.content_eval.CopilotClient", return_value=_MockClient()), \
             patch("scripts.content_eval._run_test_case_async", side_effect=_fake_run_test_case_async), \
             patch("scripts.content_eval._grade_run_async", side_effect=_fake_grade_run_async):
            run_content_eval(
                skill_path=skill_dir,
                evals_path=evals_path,
                skip_baseline=True,
                skip_interpret=True,
            )

        iter_dir = skill_dir / "eval-workspace" / "iteration-1"
        eval_dirs = list(iter_dir.glob("eval-*"))
        assert len(eval_dirs) == 2  # two eval cases

    def test_with_skill_and_baseline_dirs_created(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        evals_path = _make_evals_file(tmp_path, [
            {"eval_id": 0, "prompt": "P", "assertions": ["A"]},
        ])

        with patch("scripts.content_eval.CopilotClient", return_value=_MockClient()), \
             patch("scripts.content_eval._run_test_case_async", side_effect=_fake_run_test_case_async), \
             patch("scripts.content_eval._grade_run_async", side_effect=_fake_grade_run_async):
            run_content_eval(
                skill_path=skill_dir,
                evals_path=evals_path,
                skip_baseline=False,
                skip_interpret=True,
            )

        eval_dir = skill_dir / "eval-workspace" / "iteration-1" / "eval-0"
        assert (eval_dir / "with_skill").is_dir()
        assert (eval_dir / "without_skill").is_dir()

    def test_skip_baseline_omits_without_skill(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        evals_path = _make_evals_file(tmp_path, [
            {"eval_id": 0, "prompt": "P", "assertions": []},
        ])

        with patch("scripts.content_eval.CopilotClient", return_value=_MockClient()), \
             patch("scripts.content_eval._run_test_case_async", side_effect=_fake_run_test_case_async), \
             patch("scripts.content_eval._grade_run_async", side_effect=_fake_grade_run_async):
            run_content_eval(
                skill_path=skill_dir,
                evals_path=evals_path,
                skip_baseline=True,
                skip_interpret=True,
            )

        eval_dir = skill_dir / "eval-workspace" / "iteration-1" / "eval-0"
        assert (eval_dir / "with_skill").is_dir()
        assert not (eval_dir / "without_skill").exists()

    def test_writes_benchmark_json(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        evals_path = _make_evals_file(tmp_path, [
            {"eval_id": 0, "prompt": "P", "assertions": ["A"]},
        ])

        with patch("scripts.content_eval.CopilotClient", return_value=_MockClient()), \
             patch("scripts.content_eval._run_test_case_async", side_effect=_fake_run_test_case_async), \
             patch("scripts.content_eval._grade_run_async", side_effect=_fake_grade_run_async):
            benchmark = run_content_eval(
                skill_path=skill_dir,
                evals_path=evals_path,
                skip_baseline=True,
                skip_interpret=True,
            )

        benchmark_path = skill_dir / "eval-workspace" / "iteration-1" / "benchmark.json"
        assert benchmark_path.exists()
        data = json.loads(benchmark_path.read_text())
        assert "run_summary" in data
        # benchmark dict returned matches what was written to disk
        assert benchmark.get("run_summary") == data.get("run_summary")

    def test_multiple_runs_create_run_subdirs(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        evals_path = _make_evals_file(tmp_path, [
            {"eval_id": 0, "prompt": "P", "assertions": []},
        ])

        with patch("scripts.content_eval.CopilotClient", return_value=_MockClient()), \
             patch("scripts.content_eval._run_test_case_async", side_effect=_fake_run_test_case_async), \
             patch("scripts.content_eval._grade_run_async", side_effect=_fake_grade_run_async):
            run_content_eval(
                skill_path=skill_dir,
                evals_path=evals_path,
                skip_baseline=True,
                num_runs=2,
                skip_interpret=True,
            )

        with_skill = skill_dir / "eval-workspace" / "iteration-1" / "eval-0" / "with_skill"
        assert (with_skill / "run-1").is_dir()
        assert (with_skill / "run-2").is_dir()

    def test_launches_report_when_requested(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        evals_path = _make_evals_file(tmp_path, [
            {"eval_id": 0, "prompt": "P", "assertions": ["A"]},
        ])

        report_path = skill_dir / "eval-workspace" / "iteration-1" / "report.html"
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text("<html></html>")

        with patch("scripts.content_eval.CopilotClient", return_value=_MockClient()), \
             patch("scripts.content_eval._run_test_case_async", side_effect=_fake_run_test_case_async), \
             patch("scripts.content_eval._grade_run_async", side_effect=_fake_grade_run_async), \
             patch("scripts.content_eval._launch_viewer", return_value=report_path) as mock_launch:
            benchmark = run_content_eval(
                skill_path=skill_dir,
                evals_path=evals_path,
                skip_baseline=True,
                skip_interpret=True,
                launch_viewer=True,
                static_path=report_path,
            )

        mock_launch.assert_called_once()
        assert benchmark.get("report_path") == str(report_path)

    def test_run_test_case_called_with_correct_skill_path(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        evals_path = _make_evals_file(tmp_path, [
            {"eval_id": 0, "prompt": "P", "assertions": []},
        ])

        skill_path_calls: list = []

        async def capturing_fake(client, prompt, skill_path, run_dir, model, timeout, on_progress=None):
            skill_path_calls.append(skill_path)
            return await _fake_run_test_case_async(client, prompt, skill_path, run_dir, model, timeout, on_progress)

        with patch("scripts.content_eval.CopilotClient", return_value=_MockClient()), \
             patch("scripts.content_eval._run_test_case_async", side_effect=capturing_fake), \
             patch("scripts.content_eval._grade_run_async", side_effect=_fake_grade_run_async):
            run_content_eval(
                skill_path=skill_dir,
                evals_path=evals_path,
                skip_baseline=False,
                skip_interpret=True,
            )

        # with_skill call must have the skill path; without_skill must have None
        assert any(p == skill_dir for p in skill_path_calls), "with_skill call missing"
        assert any(p is None for p in skill_path_calls), "without_skill call missing (should be None)"

    def test_iteration_number_in_directory(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        # Pre-create iteration-1 and iteration-2 with benchmark.json so they are
        # treated as completed runs; the next iteration should therefore be 3.
        workspace = skill_dir / "eval-workspace"
        for n in (1, 2):
            d = workspace / f"iteration-{n}"
            d.mkdir(parents=True)
            (d / "benchmark.json").write_text("{}")
        evals_path = _make_evals_file(tmp_path, [{"eval_id": 0, "prompt": "P", "assertions": []}])

        with patch("scripts.content_eval.CopilotClient", return_value=_MockClient()), \
             patch("scripts.content_eval._run_test_case_async", side_effect=_fake_run_test_case_async), \
             patch("scripts.content_eval._grade_run_async", side_effect=_fake_grade_run_async):
            run_content_eval(
                skill_path=skill_dir,
                evals_path=evals_path,
                skip_baseline=True,
                skip_interpret=True,
            )

        assert (workspace / "iteration-3").is_dir()

    def test_resumes_incomplete_iteration(self, tmp_path):
        """An iteration dir without benchmark.json is incomplete; re-running should
        continue it rather than create a new iteration."""
        skill_dir = _make_skill_dir(tmp_path)
        workspace = skill_dir / "eval-workspace"
        # iteration-1 is complete; iteration-2 exists but has no benchmark.json
        iter1 = workspace / "iteration-1"
        iter1.mkdir(parents=True)
        (iter1 / "benchmark.json").write_text("{}")
        (workspace / "iteration-2").mkdir(parents=True)
        evals_path = _make_evals_file(tmp_path, [{"eval_id": 0, "prompt": "P", "assertions": []}])

        with patch("scripts.content_eval.CopilotClient", return_value=_MockClient()), \
             patch("scripts.content_eval._run_test_case_async", side_effect=_fake_run_test_case_async), \
             patch("scripts.content_eval._grade_run_async", side_effect=_fake_grade_run_async):
            run_content_eval(
                skill_path=skill_dir,
                evals_path=evals_path,
                skip_baseline=True,
                skip_interpret=True,
                launch_viewer=False,
            )

        # Should have completed iteration-2, not created iteration-3
        assert (workspace / "iteration-2" / "benchmark.json").exists()
        assert not (workspace / "iteration-3").exists()

    def test_retry_cleans_run_dir_and_emits_retry_updates(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        evals_path = _make_evals_file(tmp_path, [
            {"eval_id": 0, "prompt": "P", "assertions": ["A"]},
        ])

        attempts: dict[str, int] = {}

        async def flaky_run(client, prompt, skill_path, run_dir, model, timeout, on_progress=None):
            run_key = str(run_dir)
            attempt = attempts.get(run_key, 0) + 1
            attempts[run_key] = attempt
            outputs = run_dir / "outputs"
            outputs.mkdir(parents=True, exist_ok=True)
            if attempt == 1:
                (outputs / "stale.txt").write_text("stale")
                raise RuntimeError("transient failure")
            (outputs / "fresh.txt").write_text("fresh")
            timing = {"total_tokens": 10, "duration_ms": 100, "total_duration_seconds": 0.1}
            (run_dir / "timing.json").write_text(json.dumps(timing))
            return timing

        async def verifying_grade(client, expectations, run_dir, model=None, timeout=180, on_progress=None):
            assert not (run_dir / "outputs" / "stale.txt").exists()
            grading = {
                "expectations": [{"text": "A", "passed": True, "evidence": "ok"}],
                "summary": {"passed": 1, "failed": 0, "total": 1, "pass_rate": 1.0},
                "claims": [],
                "user_notes_summary": {"uncertainties": [], "needs_review": [], "workarounds": []},
                "eval_feedback": {"suggestions": [], "overall": "OK"},
            }
            (run_dir / "grading.json").write_text(json.dumps(grading))
            return grading

        statuses: list[str] = []

        def on_update(eval_id: str, config: str, run_idx: int, status: str) -> None:
            statuses.append(status)

        with patch("scripts.content_eval.CopilotClient", return_value=_MockClient()), \
             patch("scripts.content_eval._run_test_case_async", side_effect=flaky_run), \
             patch("scripts.content_eval._grade_run_async", side_effect=verifying_grade):
            run_content_eval(
                skill_path=skill_dir,
                evals_path=evals_path,
                skip_baseline=True,
                skip_interpret=True,
                on_update=on_update,
            )

        assert "error" in statuses
        assert "retry" in statuses
        assert "done" in statuses

    def test_keyboard_interrupt_returns_partial_results(self, tmp_path):
        """KeyboardInterrupt (e.g. from hibernation) should NOT crash the run.
        Instead it should aggregate whatever partial results exist and return normally."""
        skill_dir = _make_skill_dir(tmp_path)
        evals_path = _make_evals_file(tmp_path, [
            {"eval_id": 0, "prompt": "P", "assertions": ["A"]},
        ])

        async def interrupting_run(client, prompt, skill_path, run_dir, model, timeout, on_progress=None):
            raise KeyboardInterrupt()

        with patch("scripts.content_eval.CopilotClient", return_value=_MockClient()), \
             patch("scripts.content_eval._run_test_case_async", side_effect=interrupting_run), \
             patch("scripts.content_eval._grade_run_async", side_effect=_fake_grade_run_async):
            # Should NOT raise — partial results are aggregated instead
            result = run_content_eval(
                skill_path=skill_dir,
                evals_path=evals_path,
                skip_baseline=True,
                skip_interpret=True,
                launch_viewer=False,
            )
        assert isinstance(result, dict)


# ---------------------------------------------------------------------------
# _parse_generated_cases
# ---------------------------------------------------------------------------

class TestParseGeneratedCases:
    def test_parses_tagged_response(self):
        response = """Here are the cases:
<eval_cases>
[
  {"eval_id": 0, "eval_name": "basic-test", "prompt": "Do X", "assertions": ["A", "B"]},
  {"eval_id": 1, "eval_name": "edge-case", "prompt": "Do Y", "assertions": ["C"]}
]
</eval_cases>
"""
        result = _parse_generated_cases(response)
        assert len(result) == 2
        assert result[0]["eval_id"] == 0
        assert result[0]["eval_name"] == "basic-test"
        assert result[0]["prompt"] == "Do X"
        assert result[0]["assertions"] == ["A", "B"]

    def test_parses_bare_json_array(self):
        response = '[{"prompt": "Hello", "assertions": ["check"]}]'
        result = _parse_generated_cases(response)
        assert len(result) == 1
        assert result[0]["eval_id"] == 0
        assert result[0]["eval_name"] == "eval-0"
        assert result[0]["prompt"] == "Hello"

    def test_raises_on_invalid_response(self):
        with pytest.raises(ValueError, match="Could not parse"):
            _parse_generated_cases("no json here at all")

    def test_raises_on_missing_prompt(self):
        response = '<eval_cases>[{"assertions": ["A"]}]</eval_cases>'
        with pytest.raises(ValueError, match="missing 'prompt'"):
            _parse_generated_cases(response)

    def test_raises_on_empty_assertions(self):
        response = '<eval_cases>[{"prompt": "X", "assertions": []}]</eval_cases>'
        with pytest.raises(ValueError, match="no assertions"):
            _parse_generated_cases(response)

    def test_uses_expectations_as_fallback(self):
        response = '<eval_cases>[{"prompt": "X", "expectations": ["E1", "E2"]}]</eval_cases>'
        result = _parse_generated_cases(response)
        assert result[0]["assertions"] == ["E1", "E2"]


# ---------------------------------------------------------------------------
# _build_generation_prompt
# ---------------------------------------------------------------------------

class TestBuildGenerationPrompt:
    def test_includes_skill_info(self):
        prompt = _build_generation_prompt("my-skill", "Does things", "# Skill content", 3)
        assert "my-skill" in prompt
        assert "Does things" in prompt
        assert "# Skill content" in prompt
        assert "3" in prompt

    def test_truncates_long_content(self):
        long_content = "x" * 10000
        prompt = _build_generation_prompt("s", "d", long_content, 5)
        # Should be truncated to 6000 chars
        assert len(long_content[:6000]) == 6000
        assert "x" * 6000 in prompt
        assert "x" * 6001 not in prompt


# ---------------------------------------------------------------------------
# run_content_eval with generate=True
# ---------------------------------------------------------------------------

class TestRunContentEvalGenerate:
    def test_generate_creates_evals_file_and_runs(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)

        fake_response = """<eval_cases>
[
  {"eval_id": 0, "eval_name": "test-one", "prompt": "Do task", "assertions": ["Output exists"]}
]
</eval_cases>"""
        fake_usage = {"input_tokens": 100, "output_tokens": 200, "reasoning_tokens": 0, "cache_read_tokens": 0, "cache_write_tokens": 0}

        async def mock_call_copilot_text(**kwargs):
            return fake_response, fake_usage

        with patch("scripts.content_eval.CopilotClient", return_value=_MockClient()), \
             patch("scripts.content_eval._run_test_case_async", side_effect=_fake_run_test_case_async), \
             patch("scripts.content_eval._grade_run_async", side_effect=_fake_grade_run_async), \
             patch("scripts.eval.generation.call_copilot_text", side_effect=mock_call_copilot_text):
            benchmark = run_content_eval(
                skill_path=skill_dir,
                generate=True,
                generate_count=1,
                skip_baseline=True,
                skip_interpret=True,
            )

        # Verify evals file was created in the iteration directory
        evals_file = skill_dir / "eval-workspace" / "iteration-1" / "skill-evals.json"
        assert evals_file.exists()
        cases = json.loads(evals_file.read_text())
        assert len(cases) == 1
        assert cases[0]["prompt"] == "Do task"

        # Verify eval ran
        assert (skill_dir / "eval-workspace" / "iteration-1" / "eval-0").is_dir()
        assert "run_summary" in benchmark

    def test_generate_does_not_require_existing_evals(self, tmp_path):
        """When generate=True, no pre-existing evals file is needed."""
        skill_dir = _make_skill_dir(tmp_path)

        # No evals/ directory exists
        assert not (skill_dir / "evals").exists()

        fake_response = '<eval_cases>[{"eval_id": 0, "eval_name": "t", "prompt": "P", "assertions": ["A"]}]</eval_cases>'
        fake_usage = {"input_tokens": 50, "output_tokens": 100, "reasoning_tokens": 0, "cache_read_tokens": 0, "cache_write_tokens": 0}

        async def mock_call(**kwargs):
            return fake_response, fake_usage

        with patch("scripts.content_eval.CopilotClient", return_value=_MockClient()), \
             patch("scripts.content_eval._run_test_case_async", side_effect=_fake_run_test_case_async), \
             patch("scripts.content_eval._grade_run_async", side_effect=_fake_grade_run_async), \
             patch("scripts.eval.generation.call_copilot_text", side_effect=mock_call):
            run_content_eval(
                skill_path=skill_dir,
                generate=True,
                generate_count=1,
                skip_baseline=True,
                skip_interpret=True,
            )

        # Directory and file created in the iteration directory by generation
        assert (skill_dir / "eval-workspace" / "iteration-1" / "skill-evals.json").exists()
