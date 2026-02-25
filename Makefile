.PHONY: install dev-install test lint format run docker-build docker-up docker-down clean review

PYTHON := python3
PIP := pip
SRC := src/ai_code_reviewer

# ── Setup ────────────────────────────────────────────────────────────────────

install:
	$(PIP) install -e .

dev-install:
	$(PIP) install -e ".[dev]"

# ── Testing ──────────────────────────────────────────────────────────────────

test:
	pytest tests/ -v

test-cov:
	pytest tests/ -v --cov=$(SRC) --cov-report=html --cov-report=term

# ── Code Quality ─────────────────────────────────────────────────────────────

lint:
	ruff check $(SRC) tests/

format:
	ruff format $(SRC) tests/
	ruff check --fix $(SRC) tests/

# ── Running ──────────────────────────────────────────────────────────────────

run:
	uvicorn ai_code_reviewer.main:app --reload --host 0.0.0.0 --port 8000

run-prod:
	uvicorn ai_code_reviewer.main:app --host 0.0.0.0 --port 8000 --workers 4

# ── Docker ───────────────────────────────────────────────────────────────────

docker-build:
	docker build -t ai-code-reviewer .

docker-up:
	docker compose up -d

docker-down:
	docker compose down

docker-logs:
	docker compose logs -f

# ── CLI Shortcuts ─────────────────────────────────────────────────────────────

review-sample:
	ai-review review sample_diffs/python_bug.patch

review-security-sample:
	ai-review review sample_diffs/security_issue.patch --profile security

# ── Clean ────────────────────────────────────────────────────────────────────

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete 2>/dev/null || true
	rm -rf .pytest_cache htmlcov .coverage dist build *.egg-info
