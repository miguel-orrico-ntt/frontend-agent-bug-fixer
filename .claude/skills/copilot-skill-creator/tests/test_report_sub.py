"""Tests for scripts/report/ sub-package modules.

Covers formatting._choose_best_history_entry, _pct, _word_diff_html.
"""

from __future__ import annotations

import pytest

from scripts.report.formatting import _choose_best_history_entry, _pct, _word_diff_html


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _entry(iteration: int, train_passed: int = 0, test_passed: int | None = None,
           train_total: int = 2, test_results: list | None = None) -> dict:
    return {
        "iteration": iteration,
        "train_passed": train_passed,
        "passed": train_passed,  # backward-compat alias
        "test_passed": test_passed,
        "test_results": test_results,
    }


# ---------------------------------------------------------------------------
# _choose_best_history_entry
# ---------------------------------------------------------------------------

class TestChooseBestHistoryEntry:
    def test_returns_none_for_empty_history(self):
        assert _choose_best_history_entry([]) is None

    def test_selects_highest_train_passed_when_no_test(self):
        history = [_entry(1, train_passed=1), _entry(2, train_passed=3), _entry(3, train_passed=2)]
        best = _choose_best_history_entry(history)
        assert best["iteration"] == 2

    def test_breaks_tie_by_lower_iteration(self):
        history = [_entry(3, train_passed=2), _entry(1, train_passed=2)]
        best = _choose_best_history_entry(history)
        assert best["iteration"] == 1

    def test_selects_by_test_passed_when_test_results_present(self):
        history = [
            _entry(1, train_passed=2, test_passed=1, test_results=[{"pass": True}]),
            _entry(2, train_passed=1, test_passed=2, test_results=[{"pass": True}]),
        ]
        best = _choose_best_history_entry(history)
        assert best["iteration"] == 2

    def test_single_entry_is_always_best(self):
        history = [_entry(1, train_passed=0)]
        assert _choose_best_history_entry(history) == history[0]

    def test_test_aware_tie_breaks_on_train_then_iteration(self):
        # Same test_passed, higher train_passed wins
        history = [
            _entry(1, train_passed=5, test_passed=2, test_results=[{}]),
            _entry(2, train_passed=3, test_passed=2, test_results=[{}]),
        ]
        best = _choose_best_history_entry(history)
        assert best["iteration"] == 1


# ---------------------------------------------------------------------------
# _pct
# ---------------------------------------------------------------------------

class TestPct:
    def test_basic_percentage(self):
        assert _pct(1, 4) == "25%"

    def test_full_percentage(self):
        assert _pct(3, 3) == "100%"

    def test_zero_numerator(self):
        assert _pct(0, 10) == "0%"

    def test_zero_denominator_returns_na(self):
        assert _pct(0, 0) == "n/a"
        assert _pct(5, 0) == "n/a"

    def test_rounds_down(self):
        # 1/3 = 33.3... → "33%"
        assert _pct(1, 3) == "33%"


# ---------------------------------------------------------------------------
# _word_diff_html
# ---------------------------------------------------------------------------

class TestWordDiffHtml:
    def test_equal_strings_no_markup(self):
        result = _word_diff_html("hello world", "hello world")
        assert "<del>" not in result
        assert "<ins>" not in result
        assert "hello" in result

    def test_replacement_produces_del_and_ins(self):
        result = _word_diff_html("old word here", "new word here")
        assert "<del>" in result
        assert "<ins>" in result
        assert "old" in result
        assert "new" in result

    def test_deletion_produces_del_only(self):
        result = _word_diff_html("keep remove keep", "keep keep")
        assert "<del>" in result
        assert "<ins>" not in result
        assert "remove" in result

    def test_insertion_produces_ins_only(self):
        result = _word_diff_html("keep keep", "keep added keep")
        assert "<ins>" in result
        assert "<del>" not in result
        assert "added" in result

    def test_special_chars_are_html_escaped(self):
        result = _word_diff_html("a <b> c", "a <b> c")
        assert "<b>" not in result or "&lt;b&gt;" in result

    def test_empty_strings_return_empty(self):
        result = _word_diff_html("", "")
        assert result == ""
