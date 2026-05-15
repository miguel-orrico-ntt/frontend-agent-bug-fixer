"""Tests for scripts/utils.py — parse_skill_md and parse_tagged_json."""

import pytest
from pathlib import Path

from scripts.utils import (
    bootstrap_delta_ci,
    calculate_stats,
    cohens_d,
    compute_classification_metrics,
    extract_tag,
    load_json_if_exists,
    load_text_if_exists,
    parse_skill_md,
    parse_tagged_json,
    strip_markdown_fence,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def write_skill(tmp_path: Path, content: str) -> Path:
    skill_dir = tmp_path / "my-skill"
    skill_dir.mkdir()
    (skill_dir / "SKILL.md").write_text(content)
    return skill_dir


# ---------------------------------------------------------------------------
# Happy-path tests
# ---------------------------------------------------------------------------

class TestParseSkillMdBasic:
    def test_parses_name_and_inline_description(self, tmp_path):
        skill_dir = write_skill(tmp_path, """\
---
name: my-skill
description: Does something useful.
---

# Body
""")
        name, description, content = parse_skill_md(skill_dir)
        assert name == "my-skill"
        assert description == "Does something useful."
        assert "# Body" in content

    def test_parses_quoted_name(self, tmp_path):
        skill_dir = write_skill(tmp_path, """\
---
name: "quoted-skill"
description: A description.
---
""")
        name, _, _ = parse_skill_md(skill_dir)
        assert name == "quoted-skill"

    def test_parses_single_quoted_name(self, tmp_path):
        skill_dir = write_skill(tmp_path, """\
---
name: 'single-quoted'
description: A description.
---
""")
        name, _, _ = parse_skill_md(skill_dir)
        assert name == "single-quoted"

    def test_parses_pipe_multiline_description(self, tmp_path):
        skill_dir = write_skill(tmp_path, """\
---
name: my-skill
description: |
  First line.
  Second line.
---
""")
        _, description, _ = parse_skill_md(skill_dir)
        assert "First line." in description
        assert "Second line." in description

    def test_parses_block_fold_multiline_description(self, tmp_path):
        skill_dir = write_skill(tmp_path, """\
---
name: my-skill
description: >
  Folded line one.
  Folded line two.
---
""")
        _, description, _ = parse_skill_md(skill_dir)
        assert "Folded line one." in description

    def test_parses_pipe_strip_multiline_description(self, tmp_path):
        skill_dir = write_skill(tmp_path, """\
---
name: my-skill
description: |-
  Stripped pipe.
  Second.
---
""")
        _, description, _ = parse_skill_md(skill_dir)
        assert "Stripped pipe." in description

    def test_returns_full_content(self, tmp_path):
        raw = "---\nname: s\ndescription: d\n---\n\nBody text\n"
        skill_dir = write_skill(tmp_path, raw)
        _, _, content = parse_skill_md(skill_dir)
        assert content == raw

    def test_extra_frontmatter_fields_are_ignored(self, tmp_path):
        skill_dir = write_skill(tmp_path, """\
---
name: my-skill
description: A description.
license: MIT
allowed-tools:
  - read_file
---
""")
        name, description, _ = parse_skill_md(skill_dir)
        assert name == "my-skill"
        assert description == "A description."

    def test_parses_quoted_description_with_colon(self, tmp_path):
        """Quoted descriptions containing ': ' must parse correctly (real-world YAML issue)."""
        skill_dir = write_skill(tmp_path, """\
---
name: my-skill
description: "Trigger words include: create plugin, new plugin."
---
""")
        _, description, _ = parse_skill_md(skill_dir)
        assert description == "Trigger words include: create plugin, new plugin."

    def test_parses_single_quoted_description_with_colon(self, tmp_path):
        skill_dir = write_skill(tmp_path, """\
---
name: my-skill
description: 'Trigger words include: create plugin.'
---
""")
        _, description, _ = parse_skill_md(skill_dir)
        assert description == "Trigger words include: create plugin."


# ---------------------------------------------------------------------------
# Error-path tests
# ---------------------------------------------------------------------------

class TestParseSkillMdErrors:
    def test_missing_opening_fence_raises(self, tmp_path):
        skill_dir = write_skill(tmp_path, "name: s\ndescription: d\n")
        with pytest.raises(ValueError, match="missing frontmatter"):
            parse_skill_md(skill_dir)

    def test_missing_closing_fence_raises(self, tmp_path):
        skill_dir = write_skill(tmp_path, "---\nname: s\ndescription: d\n")
        with pytest.raises(ValueError, match="missing frontmatter"):
            parse_skill_md(skill_dir)

    def test_missing_skill_md_raises(self, tmp_path):
        empty_dir = tmp_path / "empty"
        empty_dir.mkdir()
        with pytest.raises(FileNotFoundError):
            parse_skill_md(empty_dir)


# ---------------------------------------------------------------------------
# parse_tagged_json
# ---------------------------------------------------------------------------

class TestParseTaggedJson:
    def test_extracts_from_matching_tags(self):
        text = 'Here is the result:\n<my_tag>\n[{"key": "value"}]\n</my_tag>\nDone.'
        result = parse_tagged_json(text, "my_tag")
        assert result == [{"key": "value"}]

    def test_falls_back_to_bare_json_array(self):
        text = 'No tags here but [{"a": 1}, {"a": 2}] is present.'
        result = parse_tagged_json(text, "missing_tag")
        assert result == [{"a": 1}, {"a": 2}]

    def test_fallback_array_parsing_is_not_greedy(self):
        text = 'prefix [{"a": 1}] middle [{"b": 2}] tail'
        result = parse_tagged_json(text, "missing_tag")
        assert result == [{"a": 1}]

    def test_raises_on_no_json_found(self):
        with pytest.raises(ValueError, match="Could not parse"):
            parse_tagged_json("no json here", "tag")

    def test_raises_on_invalid_json_in_tags(self):
        text = "<tag>not valid json</tag>"
        # Falls back to bare search, also fails
        with pytest.raises(ValueError, match="Could not parse"):
            parse_tagged_json(text, "tag")

    def test_handles_whitespace_around_tags(self):
        text = "<data>  \n  [{ \"x\": 1 }]  \n  </data>"
        result = parse_tagged_json(text, "data")
        assert result == [{"x": 1}]

    def test_handles_special_regex_chars_in_tag(self):
        text = "<my.tag>[{\"ok\": true}]</my.tag>"
        result = parse_tagged_json(text, "my.tag")
        assert result == [{"ok": True}]


# ---------------------------------------------------------------------------
# extract_tag
# ---------------------------------------------------------------------------


class TestExtractTag:
    def test_extracts_content_from_matching_tags(self):
        assert extract_tag("<foo>bar</foo>", "foo") == "bar"

    def test_strips_surrounding_whitespace(self):
        assert extract_tag("<foo>  hello  </foo>", "foo") == "hello"

    def test_multiline_content(self):
        text = "<plan>\nLine 1\nLine 2\n</plan>"
        assert extract_tag(text, "plan") == "Line 1\nLine 2"

    def test_falls_back_to_full_stripped_text_when_no_match(self):
        assert extract_tag("  no tags here  ", "foo") == "no tags here"

    def test_handles_nested_angle_brackets(self):
        text = "<code>if x > 0: print(x)</code>"
        assert extract_tag(text, "code") == "if x > 0: print(x)"

    def test_tag_with_special_chars_is_escaped(self):
        # tag name with a dot — regex escaping prevents mismatches
        result = extract_tag("<a.b>content</a.b>", "a.b")
        assert result == "content"

    def test_empty_tag_content(self):
        assert extract_tag("<foo></foo>", "foo") == ""


# ---------------------------------------------------------------------------
# strip_markdown_fence
# ---------------------------------------------------------------------------


class TestStripMarkdownFence:
    def test_strips_plain_fence(self):
        text = "```\nhello world\n```"
        assert strip_markdown_fence(text) == "hello world"

    def test_strips_markdown_fence(self):
        text = "```markdown\n# Heading\n```"
        assert strip_markdown_fence(text) == "# Heading"

    def test_strips_md_fence(self):
        text = "```md\n# Heading\n```"
        assert strip_markdown_fence(text) == "# Heading"

    def test_returns_unchanged_when_no_fence(self):
        text = "just plain text"
        assert strip_markdown_fence(text) == "just plain text"

    def test_strips_surrounding_whitespace(self):
        text = "  ```\nhello\n```  "
        assert strip_markdown_fence(text) == "hello"

    def test_does_not_strip_partial_fence(self):
        text = "```python\ncode here\n```"
        # Only markdown/md fences are stripped; python fence should be left
        assert strip_markdown_fence(text) == text.strip()

    def test_multiline_content_preserved(self):
        text = "```markdown\nLine 1\nLine 2\nLine 3\n```"
        assert strip_markdown_fence(text) == "Line 1\nLine 2\nLine 3"


# ---------------------------------------------------------------------------
# load_text_if_exists
# ---------------------------------------------------------------------------


class TestLoadTextIfExists:
    def test_reads_existing_file(self, tmp_path):
        f = tmp_path / "test.txt"
        f.write_text("hello")
        assert load_text_if_exists(f) == "hello"

    def test_returns_default_when_missing(self, tmp_path):
        assert load_text_if_exists(tmp_path / "missing.txt") == ""

    def test_returns_custom_default_when_missing(self, tmp_path):
        assert load_text_if_exists(tmp_path / "missing.txt", default="N/A") == "N/A"

    def test_returns_default_for_directory(self, tmp_path):
        assert load_text_if_exists(tmp_path) == ""

    def test_reads_empty_file(self, tmp_path):
        f = tmp_path / "empty.txt"
        f.write_text("")
        assert load_text_if_exists(f) == ""


# ---------------------------------------------------------------------------
# load_json_if_exists
# ---------------------------------------------------------------------------


class TestLoadJsonIfExists:
    def test_reads_valid_json_dict(self, tmp_path):
        f = tmp_path / "data.json"
        f.write_text('{"key": "value", "num": 42}')
        result = load_json_if_exists(f)
        assert result == {"key": "value", "num": 42}

    def test_returns_empty_dict_when_missing(self, tmp_path):
        assert load_json_if_exists(tmp_path / "missing.json") == {}

    def test_returns_empty_dict_on_invalid_json(self, tmp_path):
        f = tmp_path / "bad.json"
        f.write_text("not valid json {{{")
        assert load_json_if_exists(f) == {}

    def test_returns_empty_dict_for_json_array(self, tmp_path):
        f = tmp_path / "array.json"
        f.write_text("[1, 2, 3]")
        assert load_json_if_exists(f) == {}

    def test_returns_empty_dict_for_directory(self, tmp_path):
        assert load_json_if_exists(tmp_path) == {}


# ---------------------------------------------------------------------------
# compute_classification_metrics
# ---------------------------------------------------------------------------


class TestComputeClassificationMetrics:
    def test_perfect_classifier(self):
        m = compute_classification_metrics(tp=5, fp=0, fn=0, tn=5)
        assert m["precision"] == 1.0
        assert m["recall"] == 1.0
        assert m["accuracy"] == 1.0
        assert m["f1"] == 1.0

    def test_all_wrong(self):
        m = compute_classification_metrics(tp=0, fp=5, fn=5, tn=0)
        assert m["precision"] == 0.0
        assert m["recall"] == 0.0
        assert m["accuracy"] == 0.0

    def test_zero_division_precision(self):
        # tp=0, fp=0 → precision defaults to 0.0
        m = compute_classification_metrics(tp=0, fp=0, fn=2, tn=3)
        assert m["precision"] == 0.0

    def test_zero_division_recall(self):
        # tp=0, fn=0 → recall defaults to 0.0
        m = compute_classification_metrics(tp=0, fp=2, fn=0, tn=3)
        assert m["recall"] == 0.0

    def test_balanced_example(self):
        m = compute_classification_metrics(tp=3, fp=1, fn=1, tn=3)
        assert m["precision"] == pytest.approx(0.75)
        assert m["recall"] == pytest.approx(0.75)
        assert m["accuracy"] == pytest.approx(0.75)
        assert m["f1"] == pytest.approx(0.75)


# ---------------------------------------------------------------------------
# calculate_stats
# ---------------------------------------------------------------------------


class TestCalculateStats:
    def test_single_value(self):
        s = calculate_stats([0.8])
        assert s["mean"] == 0.8
        assert s["stddev"] == 0.0
        assert s["min"] == 0.8
        assert s["max"] == 0.8

    def test_multiple_values(self):
        s = calculate_stats([0.0, 0.5, 1.0])
        assert s["mean"] == pytest.approx(0.5)
        assert s["min"] == 0.0
        assert s["max"] == 1.0
        assert s["stddev"] > 0

    def test_empty_list(self):
        s = calculate_stats([])
        assert s == {"mean": 0.0, "stddev": 0.0, "min": 0.0, "max": 0.0}

    def test_identical_values_zero_stddev(self):
        s = calculate_stats([0.5, 0.5, 0.5])
        assert s["stddev"] == 0.0
        assert s["mean"] == 0.5

    def test_returns_rounded_values(self):
        s = calculate_stats([1 / 3, 2 / 3])
        # Should be rounded to 4 decimal places
        assert len(str(s["mean"]).split(".")[-1]) <= 4


# ---------------------------------------------------------------------------
# bootstrap_delta_ci
# ---------------------------------------------------------------------------


class TestBootstrapDeltaCi:
    def test_returns_tuple_of_two_floats(self):
        result = bootstrap_delta_ci([1.0, 1.0, 1.0], [0.0, 0.0, 0.0])
        assert isinstance(result, tuple)
        assert len(result) == 2

    def test_positive_delta_when_a_better(self):
        lo, hi = bootstrap_delta_ci([1.0] * 20, [0.0] * 20)
        assert lo > 0 and hi > 0

    def test_negative_delta_when_b_better(self):
        lo, hi = bootstrap_delta_ci([0.0] * 20, [1.0] * 20)
        assert lo < 0 and hi < 0

    def test_returns_none_for_empty_input(self):
        assert bootstrap_delta_ci([], [1.0, 2.0]) is None
        assert bootstrap_delta_ci([1.0, 2.0], []) is None

    def test_ci_ordered_low_before_high(self):
        lo, hi = bootstrap_delta_ci([0.6, 0.7, 0.8], [0.4, 0.5, 0.6])
        assert lo <= hi


# ---------------------------------------------------------------------------
# cohens_d
# ---------------------------------------------------------------------------


class TestCohensD:
    def test_positive_effect_when_a_higher(self):
        d = cohens_d([0.8, 1.0, 1.2], [0.2, 0.4, 0.6])
        assert d is not None
        assert d > 0

    def test_negative_effect_when_b_higher(self):
        d = cohens_d([0.2, 0.4, 0.6], [0.8, 1.0, 1.2])
        assert d is not None
        assert d < 0

    def test_zero_effect_for_identical_groups(self):
        d = cohens_d([0.5, 0.5, 0.5], [0.5, 0.5, 0.5])
        assert d is None  # pooled_std == 0

    def test_returns_none_for_insufficient_samples(self):
        assert cohens_d([1.0], [0.0, 0.5]) is None
        assert cohens_d([1.0, 0.5], [0.0]) is None

    def test_returns_none_when_variance_zero_even_if_means_differ(self):
        assert cohens_d([1.0, 1.0], [2.0, 2.0]) is None

    def test_returns_rounded_float(self):
        d = cohens_d([0.8, 0.9, 0.7], [0.4, 0.5, 0.3])
        assert d is not None
        assert isinstance(d, float)
        assert len(str(abs(d)).split(".")[-1]) <= 4
