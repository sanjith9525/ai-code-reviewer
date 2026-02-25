"""Tests for the FastAPI routes."""
from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from ai_code_reviewer.main import create_app
from ai_code_reviewer.models.enums import IssueCategory, ReviewStatus, Severity
from ai_code_reviewer.models.review import ReviewIssue, ReviewResult


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def client():
    app = create_app()
    return TestClient(app)


@pytest.fixture
def completed_result(sample_diff):
    result = ReviewResult(
        status=ReviewStatus.COMPLETED,
        diff_hash="abc123def456",
        model="gpt-4o-mini",
        profile="general",
        issues=[
            ReviewIssue(
                file_path="src/auth.py",
                line_number=23,
                severity=Severity.HIGH,
                category=IssueCategory.SECURITY,
                title="SQL Injection Risk",
                description="User-controlled value interpolated directly into SQL query.",
                suggestion="Use parameterised queries or an ORM.",
            )
        ],
        duration_seconds=1.23,
    )
    result.summary = result.compute_summary()
    return result


# ---------------------------------------------------------------------------
# /health
# ---------------------------------------------------------------------------


def test_health_returns_200(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200


def test_health_status_ok(client):
    data = client.get("/api/v1/health").json()
    assert data["status"] == "ok"


def test_health_has_model(client):
    data = client.get("/api/v1/health").json()
    assert "model" in data


def test_health_has_profiles(client):
    data = client.get("/api/v1/health").json()
    assert "profiles" in data
    assert isinstance(data["profiles"], list)


# ---------------------------------------------------------------------------
# /profiles
# ---------------------------------------------------------------------------


def test_profiles_returns_200(client):
    assert client.get("/api/v1/profiles").status_code == 200


def test_profiles_includes_general(client):
    data = client.get("/api/v1/profiles").json()
    names = [p["name"] for p in data["profiles"]]
    assert "general" in names


def test_profiles_includes_security(client):
    data = client.get("/api/v1/profiles").json()
    names = [p["name"] for p in data["profiles"]]
    assert "security" in names


def test_profiles_have_required_fields(client):
    data = client.get("/api/v1/profiles").json()
    for profile in data["profiles"]:
        assert "name" in profile
        assert "description" in profile
        assert "focus_areas" in profile


# ---------------------------------------------------------------------------
# POST /reviews
# ---------------------------------------------------------------------------


def test_create_review_calls_reviewer(client, sample_diff, completed_result):
    with patch("ai_code_reviewer.api.routes.CodeReviewer") as MockReviewer, \
         patch("ai_code_reviewer.api.routes.ReviewStorage") as MockStorage:

        reviewer_instance = AsyncMock()
        reviewer_instance.review = AsyncMock(return_value=completed_result)
        MockReviewer.return_value = reviewer_instance

        storage_instance = AsyncMock()
        MockStorage.return_value = storage_instance

        response = client.post(
            "/api/v1/reviews",
            json={"diff": sample_diff, "profile": "general"},
        )

    assert response.status_code == 200
    data = response.json()
    assert "id" in data
    assert "status" in data


def test_create_review_too_short_diff(client):
    response = client.post(
        "/api/v1/reviews",
        json={"diff": "abc", "profile": "general"},
    )
    # Pydantic min_length=10 → 422 Unprocessable Entity
    assert response.status_code == 422


def test_create_review_unknown_profile(client, sample_diff):
    with patch("ai_code_reviewer.api.routes.CodeReviewer") as MockReviewer, \
         patch("ai_code_reviewer.api.routes.ReviewStorage") as MockStorage:

        reviewer_instance = AsyncMock()
        reviewer_instance.review = AsyncMock(
            side_effect=ValueError("Unknown profile 'nonexistent'")
        )
        MockReviewer.return_value = reviewer_instance
        MockStorage.return_value = AsyncMock()

        response = client.post(
            "/api/v1/reviews",
            json={"diff": sample_diff, "profile": "nonexistent"},
        )

    assert response.status_code == 400


# ---------------------------------------------------------------------------
# GET /reviews
# ---------------------------------------------------------------------------


def test_list_reviews_returns_200(client):
    with patch("ai_code_reviewer.api.routes.ReviewStorage") as MockStorage:
        storage_instance = AsyncMock()
        storage_instance.list_recent = AsyncMock(return_value=[])
        MockStorage.return_value = storage_instance

        response = client.get("/api/v1/reviews")

    assert response.status_code == 200


def test_list_reviews_empty_list(client):
    with patch("ai_code_reviewer.api.routes.ReviewStorage") as MockStorage:
        storage_instance = AsyncMock()
        storage_instance.list_recent = AsyncMock(return_value=[])
        MockStorage.return_value = storage_instance

        data = client.get("/api/v1/reviews").json()

    assert data["reviews"] == []
    assert data["total"] == 0


def test_list_reviews_returns_results(client, completed_result):
    with patch("ai_code_reviewer.api.routes.ReviewStorage") as MockStorage:
        storage_instance = AsyncMock()
        storage_instance.list_recent = AsyncMock(return_value=[completed_result])
        MockStorage.return_value = storage_instance

        data = client.get("/api/v1/reviews").json()

    assert data["total"] == 1
    assert len(data["reviews"]) == 1


def test_list_reviews_limit_param(client):
    with patch("ai_code_reviewer.api.routes.ReviewStorage") as MockStorage:
        storage_instance = AsyncMock()
        storage_instance.list_recent = AsyncMock(return_value=[])
        MockStorage.return_value = storage_instance

        response = client.get("/api/v1/reviews?limit=5")

    assert response.status_code == 200


# ---------------------------------------------------------------------------
# GET /reviews/{id}
# ---------------------------------------------------------------------------


def test_get_review_not_found(client):
    with patch("ai_code_reviewer.api.routes.ReviewStorage") as MockStorage:
        storage_instance = AsyncMock()
        storage_instance.get = AsyncMock(return_value=None)
        MockStorage.return_value = storage_instance

        response = client.get("/api/v1/reviews/nonexistent-uuid")

    assert response.status_code == 404


def test_get_review_found(client, completed_result):
    with patch("ai_code_reviewer.api.routes.ReviewStorage") as MockStorage:
        storage_instance = AsyncMock()
        storage_instance.get = AsyncMock(return_value=completed_result)
        MockStorage.return_value = storage_instance

        response = client.get(f"/api/v1/reviews/{completed_result.id}")

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == completed_result.id
