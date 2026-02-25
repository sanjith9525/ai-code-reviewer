"""Pydantic request/response models for the FastAPI layer."""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field

from ..models.review import ReviewResult


class ReviewRequest(BaseModel):
    diff: str = Field(..., description="Unified diff text to review", min_length=10)
    profile: str = Field(default="general", description="Review profile")
    model: Optional[str] = Field(default=None, description="LLM model override")
    save: bool = Field(default=True, description="Persist result to history")


class GitHubReviewRequest(BaseModel):
    owner: str = Field(..., description="GitHub repository owner")
    repo: str = Field(..., description="GitHub repository name")
    pr_number: int = Field(..., description="Pull request number", gt=0)
    profile: str = Field(default="general", description="Review profile")
    model: Optional[str] = Field(default=None, description="LLM model override")
    post_comment: bool = Field(default=False, description="Post review as PR comment")
    token: Optional[str] = Field(default=None, description="GitHub token override")


class ReviewListResponse(BaseModel):
    reviews: List[ReviewResult]
    total: int


class HealthResponse(BaseModel):
    status: str
    version: str
    model: str
    profiles: List[str]


class ProfileInfo(BaseModel):
    name: str
    description: str
    focus_areas: List[str]


class ProfilesResponse(BaseModel):
    profiles: List[ProfileInfo]
