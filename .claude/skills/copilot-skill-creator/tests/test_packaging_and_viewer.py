"""Tests for packaging and viewer robustness fixes."""

from __future__ import annotations

import zipfile
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts.eval.viewer import _launch_viewer
from scripts.package_skill import package_skill


class TestPackageSkillSymlinks:
    def test_skips_symlinked_files(self, tmp_path):
        skill_dir = tmp_path / "my-skill"
        skill_dir.mkdir()
        (skill_dir / "SKILL.md").write_text(
            "---\nname: my-skill\ndescription: A test skill.\n---\n\n# Skill\n"
        )
        (skill_dir / "local.txt").write_text("local")

        outside = tmp_path / "outside.txt"
        outside.write_text("secret")
        link_path = skill_dir / "external-link.txt"

        try:
            link_path.symlink_to(outside)
        except (OSError, NotImplementedError):
            pytest.skip("Symlinks are not available in this test environment")

        result = package_skill(skill_dir, output_dir=tmp_path / "dist")
        assert result is not None

        with zipfile.ZipFile(result, "r") as zf:
            names = set(zf.namelist())

        assert "my-skill/local.txt" in names
        assert "my-skill/external-link.txt" not in names


class TestViewerLaunch:
    def _setup_paths(self, tmp_path: Path) -> tuple[Path, Path, Path]:
        iter_dir = tmp_path / "iteration-1"
        iter_dir.mkdir()
        benchmark_path = iter_dir / "benchmark.json"
        benchmark_path.write_text("{}")
        viewer_script = tmp_path / "generate_review.py"
        viewer_script.write_text("# dummy viewer script\n")
        return iter_dir, benchmark_path, viewer_script

    def test_returns_none_when_subprocess_fails(self, tmp_path):
        iter_dir, benchmark_path, viewer_script = self._setup_paths(tmp_path)
        logs: list[str] = []

        with patch("scripts.eval.viewer._VIEWER_SCRIPT", viewer_script), \
             patch("scripts.eval.viewer.subprocess.run") as mock_run, \
             patch("threading.Thread") as mock_thread:
            mock_run.return_value.returncode = 1
            mock_run.return_value.stdout = ""
            mock_run.return_value.stderr = "boom"
            mock_thread.return_value.start.return_value = None

            result = _launch_viewer(
                iter_dir=iter_dir,
                skill_name="s",
                benchmark_path=benchmark_path,
                previous_workspace=None,
                static_path=iter_dir / "report.html",
                verbose=False,
                on_log=logs.append,
                skill_path=None,
            )

        assert result is None
        assert any("viewer generation failed" in line for line in logs)

    def test_returns_none_when_report_missing(self, tmp_path):
        iter_dir, benchmark_path, viewer_script = self._setup_paths(tmp_path)
        logs: list[str] = []

        with patch("scripts.eval.viewer._VIEWER_SCRIPT", viewer_script), \
             patch("scripts.eval.viewer.subprocess.run") as mock_run, \
             patch("threading.Thread") as mock_thread:
            mock_run.return_value.returncode = 0
            mock_run.return_value.stdout = ""
            mock_run.return_value.stderr = ""
            mock_thread.return_value.start.return_value = None

            result = _launch_viewer(
                iter_dir=iter_dir,
                skill_name="s",
                benchmark_path=benchmark_path,
                previous_workspace=None,
                static_path=iter_dir / "report.html",
                verbose=False,
                on_log=logs.append,
                skill_path=None,
            )

        assert result is None
        assert any("did not create report" in line for line in logs)

    def test_returns_report_path_on_success(self, tmp_path):
        iter_dir, benchmark_path, viewer_script = self._setup_paths(tmp_path)
        logs: list[str] = []
        report_path = iter_dir / "report.html"
        report_path.write_text("<html></html>")

        with patch("scripts.eval.viewer._VIEWER_SCRIPT", viewer_script), \
             patch("scripts.eval.viewer.subprocess.run") as mock_run, \
             patch("webbrowser.open", return_value=True), \
             patch("threading.Thread") as mock_thread:
            mock_run.return_value.returncode = 0
            mock_run.return_value.stdout = ""
            mock_run.return_value.stderr = ""
            mock_thread.return_value.start.return_value = None

            result = _launch_viewer(
                iter_dir=iter_dir,
                skill_name="s",
                benchmark_path=benchmark_path,
                previous_workspace=None,
                static_path=report_path,
                verbose=False,
                on_log=logs.append,
                skill_path=None,
            )

        assert result == report_path
        assert any("Report:" in line for line in logs)
