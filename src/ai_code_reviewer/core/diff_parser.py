"""Parse unified diffs into structured data."""
from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass, field
from typing import List

from unidiff import PatchSet


@dataclass
class DiffHunk:
    source_start: int
    source_length: int
    target_start: int
    target_length: int
    lines: List[str] = field(default_factory=list)


@dataclass
class DiffFile:
    path: str
    source_path: str
    is_new: bool
    is_deleted: bool
    is_renamed: bool
    hunks: List[DiffHunk] = field(default_factory=list)

    @property
    def added_lines(self) -> List[str]:
        return [line for hunk in self.hunks for line in hunk.lines if line.startswith("+")]

    @property
    def removed_lines(self) -> List[str]:
        return [line for hunk in self.hunks for line in hunk.lines if line.startswith("-")]

    @property
    def added_count(self) -> int:
        return sum(1 for hunk in self.hunks for line in hunk.lines if line.startswith("+"))

    @property
    def removed_count(self) -> int:
        return sum(1 for hunk in self.hunks for line in hunk.lines if line.startswith("-"))


@dataclass
class ParsedDiff:
    files: List[DiffFile] = field(default_factory=list)
    raw: str = ""

    @property
    def hash(self) -> str:
        return hashlib.sha256(self.raw.encode()).hexdigest()[:16]

    @property
    def total_added(self) -> int:
        return sum(f.added_count for f in self.files)

    @property
    def total_removed(self) -> int:
        return sum(f.removed_count for f in self.files)


def parse_diff(diff_text: str) -> ParsedDiff:
    """Parse a unified diff string into structured data.

    Args:
        diff_text: The raw unified diff text.

    Returns:
        A ParsedDiff object with structured file and hunk information.

    Raises:
        ValueError: If the diff text cannot be parsed.
    """
    if not diff_text or not diff_text.strip():
        raise ValueError("Diff text is empty")

    parsed = ParsedDiff(raw=diff_text)

    try:
        patch_set = PatchSet(io.StringIO(diff_text))
    except Exception as exc:
        raise ValueError(f"Failed to parse diff: {exc}") from exc

    for patched_file in patch_set:
        diff_file = DiffFile(
            path=patched_file.path,
            source_path=patched_file.source_file,
            is_new=patched_file.is_added_file,
            is_deleted=patched_file.is_removed_file,
            is_renamed=patched_file.is_rename,
        )

        for hunk in patched_file:
            diff_hunk = DiffHunk(
                source_start=hunk.source_start,
                source_length=hunk.source_length,
                target_start=hunk.target_start,
                target_length=hunk.target_length,
            )

            for line in hunk:
                if line.is_added:
                    diff_hunk.lines.append(f"+{line.value.rstrip()}")
                elif line.is_removed:
                    diff_hunk.lines.append(f"-{line.value.rstrip()}")
                else:
                    diff_hunk.lines.append(f" {line.value.rstrip()}")

            diff_file.hunks.append(diff_hunk)

        parsed.files.append(diff_file)

    return parsed


def format_diff_for_review(parsed: ParsedDiff) -> str:
    """Format a ParsedDiff into a readable string suitable for LLM review."""
    parts: List[str] = []

    for diff_file in parsed.files:
        if diff_file.is_new:
            status = "NEW FILE"
        elif diff_file.is_deleted:
            status = "DELETED"
        elif diff_file.is_renamed:
            status = f"RENAMED from {diff_file.source_path}"
        else:
            status = "MODIFIED"

        parts.append(f"\n### File: {diff_file.path} [{status}]")
        parts.append(f"Changes: +{diff_file.added_count} lines / -{diff_file.removed_count} lines")

        for idx, hunk in enumerate(diff_file.hunks, 1):
            end_line = hunk.target_start + max(hunk.target_length - 1, 0)
            parts.append(
                f"\nHunk {idx} (target lines {hunk.target_start}–{end_line}):"
            )
            parts.extend(hunk.lines)

    return "\n".join(parts)
