FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy dependency files first for layer caching
COPY requirements.txt pyproject.toml ./
COPY src/ ./src/

# Install Python dependencies
RUN pip install --no-cache-dir -e .

# Create data directory for SQLite
RUN mkdir -p /data

# Copy application code
COPY . .

# Environment defaults (overridden at runtime)
ENV LLM_MODEL=gpt-4o-mini \
    API_HOST=0.0.0.0 \
    API_PORT=8000 \
    DB_PATH=/data/reviews.db

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/health || exit 1

CMD ["uvicorn", "ai_code_reviewer.main:app", "--host", "0.0.0.0", "--port", "8000"]
