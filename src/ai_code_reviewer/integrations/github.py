"""GitHub integration — fetch PR diffs and post review comments."""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Optional

import httpx

from ..config import Settings, get_settings
from ..models.enums import Severity
from ..models.review import ReviewIssue, ReviewResult

if TYPE_CHECKING:
    from ..core.reviewer import CodeReviewer

logger = logging.getLogger(__name__)

_SEVERITY_EMOJI: dict[Severity, str] = {
    Severity.CRITICAL: "🔴",
    Severity.HIGH: "🟠",
    Severity.MEDIUM: "🟡",
    Severity.LOW: "🔵",
    Severity.INFO: "ℹ️",
}

_GH_API = "https://api.github.com"


class GitHubClient:
    """Thin async client for the GitHub REST API."""

    def __init__(
        self,
        token: Optional[str] = None,
        settings: Optional[Settings] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.token = token or self.settings.github_token
        self._headers: dict[str, str] = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "ai-code-reviewer/1.0",
        }
        if self.token:
            self._headers["Authorization"] = f"token {self.token}"

    # ------------------------------------------------------------------
    # API calls
    # ------------------------------------------------------------------

    async def get_pr_diff(self, owner: str, repo: str, pr_number: int) -> str:
        """Return the unified diff for a pull request."""
        url = f"{_GH_API}/repos/{owner}/{repo}/pulls/{pr_number}"
        headers = {**self._headers, "Accept": "application/vnd.github.v3.diff"}
        async with httpx.AsyncClient(follow_redirects=True, timeout=30) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            return response.text

    async def get_pr_info(self, owner: str, repo: str, pr_number: int) -> dict:
        """Return PR metadata as a dict."""
        url = f"{_GH_API}/repos/{owner}/{repo}/pulls/{pr_number}"
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(url, headers=self._headers)
            response.raise_for_status()
            return response.json()

    async def post_review_comment(
        self,
        owner: str,
        repo: str,
        pr_number: int,
        result: ReviewResult,
    ) -> dict:
        """Post a review body comment on a pull request."""
        url = f"{_GH_API}/repos/{owner}/{repo}/pulls/{pr_number}/reviews"
        payload = {
            "body": self._format_review_body(result),
            "event": "COMMENT",
        }
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(url, headers=self._headers, json=payload)
            response.raise_for_status()
            return response.json()

    # ------------------------------------------------------------------
    # Formatting
    # ------------------------------------------------------------------

    def _format_review_body(self, result: ReviewResult) -> str:
        lines: list[str] = ["## AI Code Review\n"]

        if result.summary:
            s = result.summary
            filled = int(s.overall_score)
            bar = "█" * filled + "░" * (10 - filled)
            lines += [
                f"**Quality Score:** `{bar}` {s.overall_score}/10.0",
                f"**Issues:** {s.total_issues} total — "
                f"🔴 {s.critical_count} critical · "
                f"🟠 {s.high_count} high · "
                f"🟡 {s.medium_count} medium · "
                f"🔵 {s.low_count} low · "
                f"ℹ️ {s.info_count} info",
                "",
            ]

        if result.issues:
            lines.append("### Issues\n")

            # Group by file
            by_file: dict[str, list[ReviewIssue]] = {}
            for issue in result.issues:
                by_file.setdefault(issue.file_path, []).append(issue)

            for file_path, issues in by_file.items():
                lines.append(f"**`{file_path}`**\n")
                for issue in issues:
                    emoji = _SEVERITY_EMOJI[issue.severity]
                    loc = f" *(line {issue.line_number})*" if issue.line_number else ""
                    lines += [
                        f"{emoji} **{issue.severity.value.upper()}** — "
                        f"{issue.title}{loc}",
                        f"> {issue.description}",
                    ]
                    if issue.suggestion:
                        lines.append(f"\n**Suggested fix:** {issue.suggestion}")
                    if issue.code_snippet:
                        lines.append(f"\n```\n{issue.code_snippet}\n```")
                    lines.append("")
        else:
            lines.append("_No issues found._ ✅\n")

        cost_str = f" · Cost: ${result.cost_usd:.4f}" if result.cost_usd else ""
        lines += [
            "---",
            f"*AI Code Reviewer · model `{result.model}` · "
            f"profile `{result.profile}`{cost_str}*",
        ]
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# High-level helper
# ---------------------------------------------------------------------------


async def review_github_pr(
    owner: str,
    repo: str,
    pr_number: int,
    reviewer: "CodeReviewer",
    post_comment: bool = False,
    token: Optional[str] = None,
) -> ReviewResult:
    """Fetch a PR diff, review it, and optionally post the result as a comment.

    Args:
        owner: GitHub repository owner (user or org).
        repo: Repository name.
        pr_number: Pull request number.
        reviewer: A configured CodeReviewer instance.
        post_comment: If True, post the review as a PR comment via the API.
        token: GitHub token (falls back to GITHUB_TOKEN env var).

    Returns:
        The ReviewResult from the LLM review.
    """
    client = GitHubClient(token=token)

    logger.info("Fetching diff for %s/%s #%d", owner, repo, pr_number)
    diff = await client.get_pr_diff(owner, repo, pr_number)

    logger.info("Running review on %d-char diff", len(diff))
    result = await reviewer.review(diff)

    if post_comment and client.token:
        logger.info("Posting review comment on %s/%s #%d", owner, repo, pr_number)
        await client.post_review_comment(owner, repo, pr_number, result)
    elif post_comment and not client.token:
        logger.warning("post_comment=True but no GitHub token configured; skipping.")

    return result
