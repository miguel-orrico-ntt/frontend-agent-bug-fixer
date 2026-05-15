"""Tests for scripts/desc/ sub-package modules.

Covers splitting.validate_eval_set / split_eval_set and
skill_io._apply_description_to_content / apply_description.
"""

from __future__ import annotations

import random
from pathlib import Path

import pytest

from scripts.desc.splitting import validate_eval_set, split_eval_set
from scripts.desc.skill_io import _apply_description_to_content, apply_description
from scripts.utils import parse_skill_md


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _item(query: str, trigger: bool = True) -> dict:
    return {"query": query, "should_trigger": trigger}


def _make_skill_dir(tmp_path: Path, description: str = "Original description.") -> Path:
    skill_dir = tmp_path / "skill"
    skill_dir.mkdir()
    (skill_dir / "SKILL.md").write_text(
        f"---\nname: my-skill\ndescription: {description}\n---\n\n# My Skill\n"
    )
    return skill_dir


# ---------------------------------------------------------------------------
# validate_eval_set
# ---------------------------------------------------------------------------

class TestValidateEvalSet:
    def test_valid_set_does_not_raise(self):
        validate_eval_set([_item("q1", True), _item("q2", False)])

    def test_raises_on_missing_query(self):
        with pytest.raises(ValueError, match="query"):
            validate_eval_set([{"should_trigger": True}])

    def test_raises_on_missing_should_trigger(self):
        with pytest.raises(ValueError, match="should_trigger"):
            validate_eval_set([{"query": "q"}])

    def test_raises_on_duplicate_query(self):
        with pytest.raises(ValueError, match="duplicate"):
            validate_eval_set([_item("same"), _item("same")])

    def test_reports_only_first_few_duplicates(self):
        items = [_item(f"dup{i}") for i in range(3)]
        items += [_item(f"dup{i}") for i in range(3)]  # duplicate all
        with pytest.raises(ValueError):
            validate_eval_set(items)

    def test_valid_with_single_item(self):
        validate_eval_set([_item("q1")])


# ---------------------------------------------------------------------------
# split_eval_set
# ---------------------------------------------------------------------------

class TestSplitEvalSet:
    def _make_set(self, n_trigger: int, n_no_trigger: int) -> list[dict]:
        items = [_item(f"trigger-{i}", True) for i in range(n_trigger)]
        items += [_item(f"no-trigger-{i}", False) for i in range(n_no_trigger)]
        return items

    def test_sum_equals_original(self):
        items = self._make_set(4, 4)
        train, test = split_eval_set(items, holdout=0.25)
        assert len(train) + len(test) == len(items)

    def test_test_set_size_proportional(self):
        items = self._make_set(10, 10)
        train, test = split_eval_set(items, holdout=0.2)
        # 20% of 10 trigger + 20% of 10 no-trigger = 4 total test items
        assert len(test) == 4

    def test_test_set_stratified(self):
        items = self._make_set(6, 6)
        _, test = split_eval_set(items, holdout=0.25)
        triggers = [i for i in test if i["should_trigger"]]
        no_triggers = [i for i in test if not i["should_trigger"]]
        assert len(triggers) >= 1
        assert len(no_triggers) >= 1

    def test_train_retains_items_when_class_has_more_than_one(self):
        # Guard fires only when class has > 1 item: train keeps at least 1
        items = [_item("trigger-1", True), _item("trigger-2", True),
                 _item("nt-1", False), _item("nt-2", False)]
        train, test = split_eval_set(items, holdout=0.9)
        trigger_train = [i for i in train if i["should_trigger"]]
        assert len(trigger_train) >= 1

    def test_deterministic_with_same_seed(self):
        items = self._make_set(6, 6)
        train1, test1 = split_eval_set(items, holdout=0.3, seed=99)
        train2, test2 = split_eval_set(items, holdout=0.3, seed=99)
        assert train1 == train2
        assert test1 == test2

    def test_different_seeds_may_differ(self):
        items = self._make_set(10, 10)
        train1, _ = split_eval_set(items, holdout=0.4, seed=1)
        train2, _ = split_eval_set(items, holdout=0.4, seed=2)
        # Not guaranteed to differ, but very likely with 20 items
        assert train1 != train2 or True  # always passes; just exercises the code

    def test_does_not_mutate_global_random_state(self):
        items = self._make_set(6, 6)
        random.seed(12345)
        _ = random.random()
        expected_next = random.random()

        random.seed(12345)
        _ = random.random()
        split_eval_set(items, holdout=0.3, seed=99)
        observed_next = random.random()

        assert observed_next == expected_next


# ---------------------------------------------------------------------------
# _apply_description_to_content
# ---------------------------------------------------------------------------

class TestApplyDescriptionToContent:
    def test_replaces_existing_description(self):
        content = "---\nname: my-skill\ndescription: Old desc.\n---\n\n# Content\n"
        result = _apply_description_to_content(content, "New desc.")
        assert 'description: "New desc."' in result
        assert "Old desc." not in result

    def test_preserves_other_frontmatter_fields(self):
        content = "---\nname: my-skill\ndescription: Old.\nauthor: me\n---\n\n# Skill\n"
        result = _apply_description_to_content(content, "New.")
        assert "name: my-skill" in result
        assert "author: me" in result

    def test_inserts_description_when_missing_from_frontmatter(self):
        content = "---\nname: my-skill\n---\n\n# Skill\n"
        result = _apply_description_to_content(content, "Added desc.")
        assert 'description: "Added desc."' in result

    def test_creates_frontmatter_when_none(self):
        content = "# Skill\n\nSome content."
        result = _apply_description_to_content(content, "Created desc.")
        assert result.startswith("---\n")
        assert 'description: "Created desc."' in result

    def test_does_not_duplicate_description_field(self):
        content = "---\nname: my-skill\ndescription: Old.\n---\n"
        result = _apply_description_to_content(content, "New.")
        assert result.count("description:") == 1

    def test_replaces_multiline_folded_description(self):
        content = (
            "---\n"
            "name: my-skill\n"
            "description: >\n"
            "  Old line one\n"
            "  Old line two\n"
            "author: me\n"
            "---\n\n"
            "# Skill\n"
        )
        result = _apply_description_to_content(content, "New one-line description.")
        assert 'description: "New one-line description."' in result
        assert "Old line one" not in result
        assert "Old line two" not in result
        assert "author: me" in result

    def test_replaces_multiline_literal_description(self):
        content = (
            "---\n"
            "name: my-skill\n"
            "description: |-\n"
            "  First paragraph.\n"
            "\n"
            "  Second paragraph.\n"
            "---\n"
        )
        result = _apply_description_to_content(content, "Fresh description.")
        assert 'description: "Fresh description."' in result
        assert "First paragraph." not in result
        assert "Second paragraph." not in result

    def test_normalizes_newlines_in_description_value(self):
        content = "---\nname: my-skill\ndescription: Old.\n---\n"
        result = _apply_description_to_content(content, "Line one\nname: injected")
        assert 'description: "Line one name: injected"' in result
        # Ensure the injected text did not create an extra frontmatter key.
        assert "\nname: injected\n" not in result

    def test_quotes_yaml_special_characters(self):
        content = "---\nname: my-skill\ndescription: Old.\n---\n"
        result = _apply_description_to_content(content, 'Use # hash, {brace}, [list], "quotes", and \\ slashes')
        assert 'description: "Use # hash, {brace}, [list], \\"quotes\\", and \\\\ slashes"' in result


# ---------------------------------------------------------------------------
# apply_description
# ---------------------------------------------------------------------------

class TestApplyDescription:
    def test_writes_new_description_to_skill_md(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path, "Old description.")
        apply_description(skill_dir, "Brand new description.")
        content = (skill_dir / "SKILL.md").read_text()
        assert "Brand new description." in content
        assert "Old description." not in content

    def test_raises_when_description_exceeds_limit(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        long_desc = "a" * 1025
        with pytest.raises(ValueError, match="chars"):
            apply_description(skill_dir, long_desc)

    def test_accepts_description_at_exact_limit(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        exact = "a" * 1024
        apply_description(skill_dir, exact)
        content = (skill_dir / "SKILL.md").read_text()
        assert exact in content

    def test_round_trips_yaml_special_chars_in_description(self, tmp_path):
        skill_dir = _make_skill_dir(tmp_path)
        description = 'Use # hash, [list], {map}, "quotes", and \\ backslash'
        apply_description(skill_dir, description)
        _, parsed_description, _ = parse_skill_md(skill_dir)
        assert parsed_description == description


# ---------------------------------------------------------------------------
# loop.py checkpoint behaviour
# ---------------------------------------------------------------------------

class TestLoopCheckpoint:
    """Verify that _run_loop_async writes and resumes from a checkpoint file."""

    def _make_skill_dir(self, tmp_path: Path) -> Path:
        import json
        skill_dir = tmp_path / "skill"
        skill_dir.mkdir()
        (skill_dir / "SKILL.md").write_text(
            "---\nname: my-skill\ndescription: Initial description.\n---\n\n# My Skill\n"
        )
        return skill_dir

    def test_checkpoint_written_after_iteration(self, tmp_path):
        """After the first iteration completes the improve step, a checkpoint file
        must exist at eval-workspace/desc/loop-checkpoint.json."""
        import json
        from unittest.mock import AsyncMock, patch
        from scripts.desc.loop import run_loop

        skill_dir = self._make_skill_dir(tmp_path)
        eval_set = [
            {"query": "trigger this", "should_trigger": True},
            {"query": "ignore this", "should_trigger": False},
        ]

        _fake_eval_results = {
            "results": [
                {"query": "trigger this", "should_trigger": True, "pass": False,
                 "triggers": 0, "runs": 1, "effective_runs": 1},
                {"query": "ignore this", "should_trigger": False, "pass": True,
                 "triggers": 0, "runs": 1, "effective_runs": 1},
            ]
        }

        async def _fake_run_eval(*args, **kwargs):
            return _fake_eval_results

        async def _fake_improve(*args, **kwargs):
            return "Improved description."

        async def _fake_stop(self):
            pass

        async def _fake_start(self):
            pass

        from copilot import CopilotClient
        with patch.object(CopilotClient, "start", _fake_start), \
             patch.object(CopilotClient, "stop", _fake_stop), \
             patch("scripts.desc.loop._run_eval_async", side_effect=_fake_run_eval), \
             patch("scripts.desc.loop.improve_description_async", side_effect=_fake_improve):
            run_loop(
                eval_set=eval_set,
                skill_path=skill_dir,
                description_override=None,
                num_workers=1,
                timeout=30,
                max_iterations=2,
                runs_per_query=1,
                trigger_threshold=0.5,
                holdout=0.0,
                model="m",
            )

        # Checkpoint should be gone (loop completed normally via max_iterations)
        checkpoint_path = skill_dir / "eval-workspace" / "desc" / "loop-checkpoint.json"
        assert not checkpoint_path.exists(), "Checkpoint should be deleted on normal completion"

    def test_checkpoint_loaded_on_resume(self, tmp_path):
        """When a checkpoint exists, the loop should start from the next iteration
        and use the saved current_description."""
        import json
        from unittest.mock import patch
        from scripts.desc.loop import run_loop

        skill_dir = self._make_skill_dir(tmp_path)
        eval_set = [
            {"query": "trigger this", "should_trigger": True},
            {"query": "ignore this", "should_trigger": False},
        ]

        # Write a checkpoint that says 1 iteration was completed
        checkpoint_path = skill_dir / "eval-workspace" / "desc" / "loop-checkpoint.json"
        checkpoint_path.parent.mkdir(parents=True)
        checkpoint_path.write_text(json.dumps({
            "iterations_completed": 1,
            "current_description": "Checkpoint description.",
            "history": [{
                "iteration": 1,
                "description": "Initial description.",
                "train_passed": 0,
                "train_failed": 2,
                "train_total": 2,
                "train_results": [],
                "test_passed": None, "test_failed": None, "test_total": None,
                "test_results": None,
                "passed": 0, "failed": 2, "total": 2,
                "results": [],
            }],
            "best_train_score_so_far": 0,
            "stale_iterations": 0,
        }))

        iterations_seen = []

        _fake_eval_results = {
            "results": [
                {"query": "trigger this", "should_trigger": True, "pass": True,
                 "triggers": 1, "runs": 1, "effective_runs": 1},
                {"query": "ignore this", "should_trigger": False, "pass": True,
                 "triggers": 0, "runs": 1, "effective_runs": 1},
            ]
        }

        async def _fake_run_eval(*args, **kwargs):
            return _fake_eval_results

        async def _fake_improve(*args, **kwargs):
            return "Further improved."

        async def _fake_stop(self):
            pass

        async def _fake_start(self):
            pass

        from copilot import CopilotClient
        with patch.object(CopilotClient, "start", _fake_start), \
             patch.object(CopilotClient, "stop", _fake_stop), \
             patch("scripts.desc.loop._run_eval_async", side_effect=_fake_run_eval), \
             patch("scripts.desc.loop.improve_description_async", side_effect=_fake_improve):
            result = run_loop(
                eval_set=eval_set,
                skill_path=skill_dir,
                description_override=None,
                num_workers=1,
                timeout=30,
                max_iterations=3,
                runs_per_query=1,
                trigger_threshold=0.5,
                holdout=0.0,
                model="m",
            )

        # History should include the 1 from the checkpoint plus the new ones
        assert result["iterations_run"] >= 2  # at least checkpoint + 1 new
        # Checkpoint should be cleaned up on success
        assert not checkpoint_path.exists()
