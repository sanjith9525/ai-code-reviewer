"""Analyse a parsed diff and build the LLM user prompt."""
from __future__ import annotations

from .diff_parser import ParsedDiff, format_diff_for_review
from .language import get_languages_in_diff


class DiffAnalysis:
    """Metadata and prompt builder for a single diff."""

    def __init__(self, parsed: ParsedDiff) -> None:
        self.parsed = parsed
        self.file_paths: list[str] = [f.path for f in parsed.files]
        self.languages: list[str] = get_languages_in_diff(self.file_paths)
        self.total_added: int = parsed.total_added
        self.total_removed: int = parsed.total_removed
        self.file_count: int = len(parsed.files)
        self.is_large: bool = len(parsed.raw) > 50_000

    # ------------------------------------------------------------------
    # Prompt construction
    # ------------------------------------------------------------------

    def build_user_prompt(self) -> str:
        """Build the user-facing prompt that will be sent to the LLM."""
        lang_str = ", ".join(self.languages) if self.languages else "Unknown"
        header = (
            "## Code Review Request\n\n"
            f"**Files changed:** {self.file_count}\n"
            f"**Languages:** {lang_str}\n"
            f"**Lines added:** +{self.total_added}\n"
            f"**Lines removed:** -{self.total_removed}\n"
        )
        if self.is_large:
            header += "\n> Note: This is a large diff; focus on the most impactful issues.\n"

        body = format_diff_for_review(self.parsed)
        return f"{header}\n## Diff\n\n{body}"

    # ------------------------------------------------------------------
    # Metadata
    # ------------------------------------------------------------------

    def summary_stats(self) -> dict:
        return {
            "file_count": self.file_count,
            "languages": self.languages,
            "total_added": self.total_added,
            "total_removed": self.total_removed,
            "diff_hash": self.parsed.hash,
            "is_large": self.is_large,
        }


def analyze_diff(parsed: ParsedDiff) -> DiffAnalysis:
    """Convenience factory: create a DiffAnalysis from a ParsedDiff."""
    return DiffAnalysis(parsed)
