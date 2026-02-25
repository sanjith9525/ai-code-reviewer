"""FastAPI route definitions."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Query

from ..config import Settings, get_settings
from ..core.profiles import get_profile, list_profiles
from ..core.reviewer import CodeReviewer
from ..integrations.github import review_github_pr
from ..storage.sqlite import ReviewStorage
from .models import (
    GitHubReviewRequest,
    HealthResponse,
    ProfileInfo,
    ProfilesResponse,
    ReviewListResponse,
    ReviewRequest,
)

logger = logging.getLogger(__name__)
router = APIRouter()


# ---------------------------------------------------------------------------
# Dependency providers
# ---------------------------------------------------------------------------


def _reviewer(settings: Settings = Depends(get_settings)) -> CodeReviewer:
    return CodeReviewer(settings=settings)


def _storage(settings: Settings = Depends(get_settings)) -> ReviewStorage:
    return ReviewStorage(db_path=settings.db_path)


# ---------------------------------------------------------------------------
# System
# ---------------------------------------------------------------------------


@router.get("/health", response_model=HealthResponse, tags=["system"])
async def health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Liveness check — returns current model and available profiles."""
    return HealthResponse(
        status="ok",
        version="1.0.0",
        model=settings.llm_model,
        profiles=[p.name for p in list_profiles()],
    )


# ---------------------------------------------------------------------------
# Profiles
# ---------------------------------------------------------------------------


@router.get("/profiles", response_model=ProfilesResponse, tags=["profiles"])
async def profiles() -> ProfilesResponse:
    """List all available review profiles."""
    return ProfilesResponse(
        profiles=[
            ProfileInfo(name=p.name, description=p.description, focus_areas=p.focus_areas)
            for p in list_profiles()
        ]
    )


# ---------------------------------------------------------------------------
# Reviews
# ---------------------------------------------------------------------------


@router.post("/reviews", tags=["reviews"])
async def create_review(
    req: ReviewRequest,
    reviewer: CodeReviewer = Depends(_reviewer),
    storage: ReviewStorage = Depends(_storage),
):
    """Submit a unified diff for LLM-powered code review.

    Returns a full ReviewResult with structured issues and summary.
    """
    try:
        result = await reviewer.review(
            diff_text=req.diff,
            profile_name=req.profile,
            model=req.model,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Unexpected error during review")
        raise HTTPException(status_code=500, detail=f"Review failed: {exc}") from exc

    if req.save:
        await storage.initialize()
        await storage.save(result)

    return result


@router.get("/reviews", response_model=ReviewListResponse, tags=["reviews"])
async def list_reviews(
    limit: int = Query(default=20, ge=1, le=100, description="Max reviews to return"),
    storage: ReviewStorage = Depends(_storage),
) -> ReviewListResponse:
    """Return the most recent *limit* reviews from history."""
    await storage.initialize()
    reviews = await storage.list_recent(limit=limit)
    return ReviewListResponse(reviews=reviews, total=len(reviews))


@router.get("/reviews/{review_id}", tags=["reviews"])
async def get_review(
    review_id: str,
    storage: ReviewStorage = Depends(_storage),
):
    """Fetch a single review by its UUID."""
    await storage.initialize()
    result = await storage.get(review_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Review {review_id!r} not found")
    return result


# ---------------------------------------------------------------------------
# GitHub
# ---------------------------------------------------------------------------


@router.post("/github/review", tags=["github"])
async def github_review(
    req: GitHubReviewRequest,
    reviewer: CodeReviewer = Depends(_reviewer),
    storage: ReviewStorage = Depends(_storage),
):
    """Fetch a GitHub PR diff, review it, and optionally post a comment."""
    try:
        result = await review_github_pr(
            owner=req.owner,
            repo=req.repo,
            pr_number=req.pr_number,
            reviewer=reviewer,
            post_comment=req.post_comment,
            token=req.token,
        )
    except Exception as exc:
        logger.exception("GitHub review failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    await storage.initialize()
    await storage.save(result)
    return result
