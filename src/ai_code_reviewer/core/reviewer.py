"""Core LLM-powered code reviewer."""
from __future__ import annotations

import json
import logging
import time
from typing import Optional

import litellm
from litellm import acompletion

from ..config import Settings, get_settings
from ..core.analyzer import analyze_diff
from ..core.diff_parser import parse_diff
from ..core.profiles import get_profile
from ..models.enums import IssueCategory, ReviewStatus, Severity
from ..models.review import ReviewIssue, ReviewResult, ReviewSummary

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _coerce_severity(value: str) -> Severity:
    try:
        return Severity(value.lower().strip())
    except ValueError:
        return Severity.INFO


def _coerce_category(value: str) -> IssueCategory:
    try:
        return IssueCategory(value.lower().strip())
    except ValueError:
        return IssueCategory.BUG


def _extract_json(raw: str) -> str:
    """Strip markdown code fences if present and return bare JSON."""
    text = raw.strip()
    if "```json" in text:
        start = text.find("```json") + 7
        end = text.rfind("```")
        return text[start:end].strip()
    if "```" in text:
        start = text.find("```") + 3
        end = text.rfind("```")
        return text[start:end].strip()
    return text


def _parse_llm_response(
    raw: str,
    model: str,
    profile: str,
    diff_hash: str,
) -> ReviewResult:
    """Parse the LLM JSON response into a ReviewResult."""
    json_str = _extract_json(raw)
    data = json.loads(json_str)

    issues: list[ReviewIssue] = []
    for item in data.get("issues", []):
        issue = ReviewIssue(
            file_path=item.get("file_path", "unknown"),
            line_number=item.get("line_number"),
            severity=_coerce_severity(item.get("severity", "info")),
            category=_coerce_category(item.get("category", "bug")),
            title=item.get("title", "Untitled issue"),
            description=item.get("description", ""),
            suggestion=item.get("suggestion") or None,
            code_snippet=item.get("code_snippet") or None,
        )
        issues.append(issue)

    result = ReviewResult(
        status=ReviewStatus.COMPLETED,
        diff_hash=diff_hash,
        model=model,
        profile=profile,
        issues=issues,
        raw_response=raw,
    )
    result.summary = result.compute_summary()
    return result


# ---------------------------------------------------------------------------
# Main reviewer class
# ---------------------------------------------------------------------------


class CodeReviewer:
    """Orchestrates diff parsing, analysis, and LLM-based code review."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()

    async def review(
        self,
        diff_text: str,
        profile_name: Optional[str] = None,
        model: Optional[str] = None,
    ) -> ReviewResult:
        """Review a diff string and return a structured ReviewResult.

        Args:
            diff_text: Raw unified diff content.
            profile_name: Review profile to use (falls back to settings default).
            model: LLM model identifier (falls back to settings default).

        Returns:
            A ReviewResult (status=COMPLETED on success, FAILED on error).
        """
        profile_name = profile_name or self.settings.default_profile
        model = model or self.settings.llm_model

        # Truncate oversized diffs
        if len(diff_text) > self.settings.max_diff_size:
            logger.warning(
                "Diff truncated from %d to %d characters",
                len(diff_text),
                self.settings.max_diff_size,
            )
            diff_text = diff_text[: self.settings.max_diff_size]

        parsed = parse_diff(diff_text)
        analysis = analyze_diff(parsed)
        profile = get_profile(profile_name)

        start = time.perf_counter()

        try:
            response = await acompletion(
                model=model,
                messages=[
                    {"role": "system", "content": profile.system_prompt},
                    {"role": "user", "content": analysis.build_user_prompt()},
                ],
                temperature=profile.temperature,
                response_format={"type": "json_object"},
            )

            elapsed = time.perf_counter() - start
            raw_content: str = response.choices[0].message.content

            result = _parse_llm_response(raw_content, model, profile_name, parsed.hash)
            result.duration_seconds = round(elapsed, 2)

            if hasattr(response, "usage") and response.usage:
                result.tokens_used = response.usage.total_tokens

            try:
                cost = litellm.completion_cost(completion_response=response)
                result.cost_usd = round(cost, 6)
            except Exception:
                pass  # Cost tracking is best-effort

            logger.info(
                "Review complete: %d issues, score %.1f, %.2fs, model=%s",
                result.summary.total_issues if result.summary else 0,
                result.summary.overall_score if result.summary else 0,
                result.duration_seconds,
                model,
            )
            return result

        except Exception as exc:
            elapsed = time.perf_counter() - start
            logger.error("Review failed after %.2fs: %s", elapsed, exc)
            failed = ReviewResult(
                status=ReviewStatus.FAILED,
                diff_hash=parsed.hash,
                model=model,
                profile=profile_name,
                raw_response=str(exc),
                duration_seconds=round(elapsed, 2),
            )
            failed.summary = failed.compute_summary()
            return failed

    async def review_file(
        self,
        file_path: str,
        profile_name: Optional[str] = None,
        model: Optional[str] = None,
    ) -> ReviewResult:
        """Load a diff from *file_path* and review it."""
        with open(file_path) as fh:
            diff_text = fh.read()
        return await self.review(diff_text, profile_name=profile_name, model=model)
