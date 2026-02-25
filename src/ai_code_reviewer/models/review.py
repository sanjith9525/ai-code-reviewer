from __future__ import annotations

from datetime import datetime
from typing import Optional, List
from uuid import uuid4

from pydantic import BaseModel, Field

from .enums import Severity, ReviewStatus, IssueCategory


class ReviewIssue(BaseModel):
    line_number: Optional[int] = None
    file_path: str
    severity: Severity
    category: IssueCategory
    title: str
    description: str
    suggestion: Optional[str] = None
    code_snippet: Optional[str] = None


class ReviewSummary(BaseModel):
    total_issues: int
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int
    info_count: int
    overall_score: float = Field(
        ge=0.0, le=10.0, description="Code quality score from 0 (worst) to 10 (best)"
    )


class ReviewResult(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    created_at: datetime = Field(default_factory=datetime.utcnow)
    status: ReviewStatus = ReviewStatus.PENDING
    diff_hash: str
    model: str
    profile: str
    issues: List[ReviewIssue] = Field(default_factory=list)
    summary: Optional[ReviewSummary] = None
    raw_response: str = ""
    cost_usd: Optional[float] = None
    tokens_used: Optional[int] = None
    duration_seconds: Optional[float] = None

    def compute_summary(self) -> ReviewSummary:
        """Compute summary statistics from the issue list."""
        counts: dict[Severity, int] = {s: 0 for s in Severity}
        for issue in self.issues:
            counts[issue.severity] += 1

        total = len(self.issues)

        # Score starts at 10; each issue deducts points by severity
        score = 10.0
        score -= counts[Severity.CRITICAL] * 2.0
        score -= counts[Severity.HIGH] * 1.0
        score -= counts[Severity.MEDIUM] * 0.5
        score -= counts[Severity.LOW] * 0.2
        score = round(max(0.0, min(10.0, score)), 1)

        return ReviewSummary(
            total_issues=total,
            critical_count=counts[Severity.CRITICAL],
            high_count=counts[Severity.HIGH],
            medium_count=counts[Severity.MEDIUM],
            low_count=counts[Severity.LOW],
            info_count=counts[Severity.INFO],
            overall_score=score,
        )
