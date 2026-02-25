"""SQLite-backed persistent storage for review results."""
from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import aiosqlite

from ..models.enums import IssueCategory, ReviewStatus, Severity
from ..models.review import ReviewIssue, ReviewResult, ReviewSummary

logger = logging.getLogger(__name__)

_DDL = """
CREATE TABLE IF NOT EXISTS reviews (
    id                TEXT PRIMARY KEY,
    created_at        TEXT NOT NULL,
    status            TEXT NOT NULL,
    diff_hash         TEXT NOT NULL,
    model             TEXT NOT NULL,
    profile           TEXT NOT NULL,
    issues_json       TEXT NOT NULL DEFAULT '[]',
    summary_json      TEXT,
    raw_response      TEXT,
    cost_usd          REAL,
    tokens_used       INTEGER,
    duration_seconds  REAL
);

CREATE INDEX IF NOT EXISTS idx_reviews_created_at ON reviews (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_reviews_diff_hash  ON reviews (diff_hash);
"""


class ReviewStorage:
    """Async SQLite storage for ReviewResult objects."""

    def __init__(self, db_path: str = "reviews.db") -> None:
        self.db_path = db_path

    async def initialize(self) -> None:
        """Create the schema if it does not yet exist."""
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(self.db_path) as db:
            await db.executescript(_DDL)
            await db.commit()
        logger.debug("Storage ready at %s", self.db_path)

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------

    async def save(self, result: ReviewResult) -> None:
        """Persist a ReviewResult (upsert by ID)."""
        issues_json = json.dumps(
            [issue.model_dump(mode="json") for issue in result.issues]
        )
        summary_json = (
            json.dumps(result.summary.model_dump(mode="json")) if result.summary else None
        )

        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT OR REPLACE INTO reviews
                  (id, created_at, status, diff_hash, model, profile,
                   issues_json, summary_json, raw_response,
                   cost_usd, tokens_used, duration_seconds)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    result.id,
                    result.created_at.isoformat(),
                    result.status.value,
                    result.diff_hash,
                    result.model,
                    result.profile,
                    issues_json,
                    summary_json,
                    result.raw_response,
                    result.cost_usd,
                    result.tokens_used,
                    result.duration_seconds,
                ),
            )
            await db.commit()
        logger.debug("Saved review %s", result.id)

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    async def get(self, review_id: str) -> Optional[ReviewResult]:
        """Retrieve a single review by its ID."""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM reviews WHERE id = ?", (review_id,)
            ) as cursor:
                row = await cursor.fetchone()
        return self._row_to_result(row) if row else None

    async def list_recent(self, limit: int = 20) -> List[ReviewResult]:
        """Return the *limit* most recent reviews, newest first."""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM reviews ORDER BY created_at DESC LIMIT ?", (limit,)
            ) as cursor:
                rows = await cursor.fetchall()
        return [self._row_to_result(r) for r in rows]

    async def get_by_hash(self, diff_hash: str) -> List[ReviewResult]:
        """Return all reviews for a specific diff hash."""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM reviews WHERE diff_hash = ? ORDER BY created_at DESC",
                (diff_hash,),
            ) as cursor:
                rows = await cursor.fetchall()
        return [self._row_to_result(r) for r in rows]

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _row_to_result(row: aiosqlite.Row) -> ReviewResult:
        issues: list[ReviewIssue] = []
        for item in json.loads(row["issues_json"] or "[]"):
            issues.append(
                ReviewIssue(
                    file_path=item["file_path"],
                    line_number=item.get("line_number"),
                    severity=Severity(item["severity"]),
                    category=IssueCategory(item["category"]),
                    title=item["title"],
                    description=item["description"],
                    suggestion=item.get("suggestion"),
                    code_snippet=item.get("code_snippet"),
                )
            )

        summary: Optional[ReviewSummary] = None
        if row["summary_json"]:
            summary = ReviewSummary(**json.loads(row["summary_json"]))

        return ReviewResult(
            id=row["id"],
            created_at=datetime.fromisoformat(row["created_at"]),
            status=ReviewStatus(row["status"]),
            diff_hash=row["diff_hash"],
            model=row["model"],
            profile=row["profile"],
            issues=issues,
            summary=summary,
            raw_response=row["raw_response"] or "",
            cost_usd=row["cost_usd"],
            tokens_used=row["tokens_used"],
            duration_seconds=row["duration_seconds"],
        )
