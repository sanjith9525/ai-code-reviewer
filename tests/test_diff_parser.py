"""Tests for the diff parser module."""
from __future__ import annotations

import pytest

from ai_code_reviewer.core.diff_parser import (
    DiffFile,
    DiffHunk,
    ParsedDiff,
    format_diff_for_review,
    parse_diff,
)


# ---------------------------------------------------------------------------
# Basic parsing
# ---------------------------------------------------------------------------


def test_parse_diff_returns_parsed_diff(sample_diff):
    result = parse_diff(sample_diff)
    assert isinstance(result, ParsedDiff)


def test_parse_diff_finds_one_file(sample_diff):
    result = parse_diff(sample_diff)
    assert len(result.files) == 1


def test_parse_diff_correct_file_path(sample_diff):
    result = parse_diff(sample_diff)
    assert result.files[0].path == "src/auth.py"


def test_parse_diff_counts_added_lines(sample_diff):
    result = parse_diff(sample_diff)
    assert result.files[0].added_count > 0


def test_parse_diff_counts_removed_lines(sample_diff):
    result = parse_diff(sample_diff)
    assert result.files[0].removed_count > 0


def test_parse_diff_total_added(sample_diff):
    result = parse_diff(sample_diff)
    assert result.total_added > 0


def test_parse_diff_total_removed(sample_diff):
    result = parse_diff(sample_diff)
    assert result.total_removed > 0


# ---------------------------------------------------------------------------
# Hash
# ---------------------------------------------------------------------------


def test_hash_is_deterministic(sample_diff):
    assert parse_diff(sample_diff).hash == parse_diff(sample_diff).hash


def test_hash_differs_for_different_diffs(sample_diff, security_diff):
    assert parse_diff(sample_diff).hash != parse_diff(security_diff).hash


def test_hash_length_is_16(sample_diff):
    assert len(parse_diff(sample_diff).hash) == 16


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


def test_empty_string_raises_value_error():
    with pytest.raises(ValueError, match="empty"):
        parse_diff("")


def test_whitespace_only_raises_value_error():
    with pytest.raises(ValueError, match="empty"):
        parse_diff("   \n\t  ")


# ---------------------------------------------------------------------------
# Multi-file diff
# ---------------------------------------------------------------------------


def test_multi_file_diff_finds_two_files(multi_file_diff):
    result = parse_diff(multi_file_diff)
    assert len(result.files) == 2


def test_multi_file_diff_paths(multi_file_diff):
    result = parse_diff(multi_file_diff)
    paths = {f.path for f in result.files}
    assert "foo.py" in paths
    assert "bar.js" in paths


# ---------------------------------------------------------------------------
# New-file detection
# ---------------------------------------------------------------------------


def test_new_file_flag(new_file_diff):
    result = parse_diff(new_file_diff)
    assert len(result.files) == 1
    assert result.files[0].is_new is True


def test_new_file_no_removed_lines(new_file_diff):
    result = parse_diff(new_file_diff)
    assert result.files[0].removed_count == 0


# ---------------------------------------------------------------------------
# Hunks
# ---------------------------------------------------------------------------


def test_hunks_present(sample_diff):
    result = parse_diff(sample_diff)
    assert len(result.files[0].hunks) >= 1


def test_hunk_has_lines(sample_diff):
    result = parse_diff(sample_diff)
    for hunk in result.files[0].hunks:
        assert len(hunk.lines) > 0


def test_added_lines_start_with_plus(sample_diff):
    result = parse_diff(sample_diff)
    for f in result.files:
        for line in f.added_lines:
            assert line.startswith("+")


def test_removed_lines_start_with_minus(sample_diff):
    result = parse_diff(sample_diff)
    for f in result.files:
        for line in f.removed_lines:
            assert line.startswith("-")


# ---------------------------------------------------------------------------
# format_diff_for_review
# ---------------------------------------------------------------------------


def test_format_includes_file_path(sample_diff):
    parsed = parse_diff(sample_diff)
    formatted = format_diff_for_review(parsed)
    assert "src/auth.py" in formatted


def test_format_includes_status(sample_diff):
    parsed = parse_diff(sample_diff)
    formatted = format_diff_for_review(parsed)
    assert "MODIFIED" in formatted


def test_format_new_file_shows_new_file(new_file_diff):
    parsed = parse_diff(new_file_diff)
    formatted = format_diff_for_review(parsed)
    assert "NEW FILE" in formatted


def test_format_includes_hunk_header(sample_diff):
    parsed = parse_diff(sample_diff)
    formatted = format_diff_for_review(parsed)
    assert "Hunk" in formatted
