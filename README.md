# AI Code Reviewer

LLM-powered code review for unified diffs. Submit a patch and receive structured,
actionable feedback with per-issue severity ratings, cost tracking, and full history.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         Clients                                      │
│   CLI (Click)        REST API (FastAPI)        GitHub PR hook        │
└──────┬───────────────────────┬────────────────────────┬─────────────┘
       │                       │                        │
       ▼                       ▼                        ▼
┌──────────────────────────────────────────────────────────────────────┐
│                        Core Pipeline                                 │
│                                                                      │
│  diff_parser.py ──► analyzer.py ──► reviewer.py ──► models/         │
│  (unidiff)          (DiffAnalysis)  (LiteLLM call)  (ReviewResult)  │
│                          │               │                           │
│                     language.py     profiles.py                      │
│                   (detect lang)    (system prompts)                  │
└────────────────────────────────────┬─────────────────────────────────┘
                                     │
              ┌──────────────────────┼──────────────────────┐
              ▼                      ▼                       ▼
       storage/sqlite.py    integrations/github.py    api/routes.py
       (review history)     (PR diff + comment)       (REST endpoints)
```

### Data flow

1. **Input** — a unified diff arrives via CLI argument, stdin, REST `POST /api/v1/reviews`, or GitHub PR fetch.
2. **Parse** — `diff_parser.py` converts the raw text into `ParsedDiff` (files → hunks → lines).
3. **Analyse** — `analyzer.py` extracts metadata (languages, line counts, hash) and builds the LLM prompt.
4. **Review** — `reviewer.py` calls the LLM via **LiteLLM** with the selected profile's system prompt and expects a JSON response.
5. **Structure** — the JSON is parsed into a `ReviewResult` with typed `ReviewIssue` objects.
6. **Store** — results are persisted to **SQLite** for later retrieval.
7. **Output** — rendered as Rich terminal output, JSON, or a GitHub PR comment.

---

## Features

| Feature | Details |
|---|---|
| **Diff parsing** | Handles unified diffs with multiple files, hunks, renames, and new/deleted files |
| **LLM review** | [LiteLLM](https://github.com/BerriAI/litellm) — supports OpenAI, Anthropic, Azure, Ollama, and 100+ providers |
| **Structured output** | Pydantic `ReviewResult` with per-issue severity, category, suggestion, and code snippet |
| **Severity ratings** | `critical` / `high` / `medium` / `low` / `info` with a 0–10 quality score |
| **Review profiles** | `general`, `security`, `performance`, `style`, `comprehensive` |
| **REST API** | FastAPI with interactive Swagger UI at `/docs` |
| **CLI** | Click CLI with Rich output, JSON mode, piped stdin |
| **GitHub integration** | Fetch PR diffs, optionally post review as a PR comment |
| **History** | SQLite-backed storage with list and get endpoints |
| **Cost tracking** | Per-review USD cost and token counts via LiteLLM |

---

## Quickstart

### 1. Install

```bash
# Clone
git clone https://github.com/your-org/ai-code-reviewer.git
cd ai-code-reviewer

# Create venv and install
python -m venv .venv && source .venv/bin/activate
pip install -e .
```

### 2. Configure

```bash
cp .env.example .env
# Edit .env — at minimum set OPENAI_API_KEY (or another provider's key)
```

### 3. Review a diff

```bash
# From a file
ai-review review sample_diffs/security_issue.patch

# From git
git diff HEAD~1 | ai-review review

# With a specific profile and model
ai-review review changes.patch --profile security --model gpt-4o

# JSON output (machine-readable)
ai-review review changes.patch --output json
```

### 4. Start the API server

```bash
ai-review serve
# or
make run
```

Open http://localhost:8000/docs for the interactive Swagger UI.

### 5. Docker

```bash
cp .env.example .env   # fill in your API key
docker compose up -d
```

---

## CLI Reference

```
Usage: ai-review [OPTIONS] COMMAND [ARGS]...

  AI Code Reviewer — LLM-powered review for unified diffs.

Commands:
  review      Review a diff file (or stdin)
  review-pr   Review a GitHub pull request
  history     Show recent review history
  profiles    List available review profiles
  serve       Start the FastAPI HTTP server
```

### `ai-review review`

```
Usage: ai-review review [OPTIONS] [DIFF_FILE]

  Review a diff FILE (or stdin if omitted / piped).

Options:
  -p, --profile [general|security|performance|style|comprehensive]
  -m, --model TEXT        LLM model override (e.g. gpt-4o, claude-3-5-sonnet)
  -o, --output [pretty|json]
  --save / --no-save      Persist result to history  [default: save]
```

### `ai-review review-pr`

```
Usage: ai-review review-pr [OPTIONS] PR_REF

  Review a GitHub pull request.
  PR_REF can be a full URL or a number (requires --repo).

Options:
  -r, --repo TEXT         GitHub repo as owner/repo
  -p, --profile TEXT
  -m, --model TEXT
  --post-comment          Post the review as a PR comment
  -o, --output [pretty|json]
```

---

## REST API

Base path: `/api/v1`

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Liveness check, current model, available profiles |
| `GET` | `/profiles` | List review profiles |
| `POST` | `/reviews` | Submit a diff for review |
| `GET` | `/reviews` | List recent reviews (`?limit=N`) |
| `GET` | `/reviews/{id}` | Fetch a review by UUID |
| `POST` | `/github/review` | Review a GitHub PR |

### `POST /api/v1/reviews` — request body

```json
{
  "diff": "diff --git a/foo.py ...",
  "profile": "general",
  "model": null,
  "save": true
}
```

### `POST /api/v1/reviews` — sample response

```json
{
  "id": "3f8a1c2d-9e4b-4f7a-b1d2-0e5f6a7b8c9d",
  "created_at": "2024-01-15T14:30:00.000Z",
  "status": "completed",
  "diff_hash": "a1b2c3d4e5f6g7h8",
  "model": "gpt-4o-mini",
  "profile": "general",
  "duration_seconds": 2.34,
  "cost_usd": 0.000312,
  "tokens_used": 1240,
  "summary": {
    "total_issues": 3,
    "critical_count": 0,
    "high_count": 1,
    "medium_count": 1,
    "low_count": 1,
    "info_count": 0,
    "overall_score": 7.8
  },
  "issues": [
    {
      "file_path": "src/user_service.py",
      "line_number": 14,
      "severity": "high",
      "category": "security",
      "title": "SQL Injection via f-string interpolation",
      "description": "The user_id parameter is directly interpolated into the SQL query without sanitisation, allowing an attacker to manipulate the query.",
      "suggestion": "Use a parameterised query: `cursor.execute('SELECT * FROM users WHERE id = ?', (user_id,))`",
      "code_snippet": "query = f\"SELECT * FROM users WHERE id = {user_id}\""
    },
    {
      "file_path": "src/user_service.py",
      "line_number": 8,
      "severity": "medium",
      "category": "security",
      "title": "Hardcoded credentials",
      "description": "SECRET_TOKEN and ADMIN_PASSWORD are hardcoded in source code, exposing credentials if the repository is ever made public or accessed by unauthorised parties.",
      "suggestion": "Load secrets from environment variables or a secrets manager (e.g. os.environ['SECRET_TOKEN']).",
      "code_snippet": "SECRET_TOKEN = \"super-secret-token-do-not-share\""
    },
    {
      "file_path": "src/user_service.py",
      "line_number": 32,
      "severity": "low",
      "category": "maintainability",
      "title": "Missing authentication on admin endpoint",
      "description": "The /admin/users route returns all user records with no authentication or authorisation check.",
      "suggestion": "Add an auth decorator or middleware before this route.",
      "code_snippet": "@app.route(\"/admin/users\")"
    }
  ],
  "raw_response": "..."
}
```

---

## Review Profiles

| Profile | Focus |
|---|---|
| `general` *(default)* | Bugs, security, performance, style, maintainability |
| `security` | OWASP Top 10, injection, auth/authz, crypto, data exposure |
| `performance` | Algorithmic complexity, N+1 queries, memory, I/O, caching |
| `style` | Naming, DRY, magic values, dead code, documentation |
| `comprehensive` | All dimensions — most thorough |

Change the default profile via the `DEFAULT_PROFILE` environment variable.

---

## Configuration

All settings are controlled via environment variables (or `.env`):

| Variable | Default | Description |
|---|---|---|
| `LLM_MODEL` | `gpt-4o-mini` | LiteLLM model identifier |
| `OPENAI_API_KEY` | — | OpenAI API key |
| `ANTHROPIC_API_KEY` | — | Anthropic API key |
| `LITELLM_API_BASE` | — | Custom LiteLLM proxy base URL |
| `API_HOST` | `0.0.0.0` | Server bind host |
| `API_PORT` | `8000` | Server bind port |
| `DB_PATH` | `reviews.db` | SQLite database path |
| `GITHUB_TOKEN` | — | GitHub personal access token |
| `DEFAULT_PROFILE` | `general` | Default review profile |
| `MAX_DIFF_SIZE` | `100000` | Maximum diff size in characters |

---

## Development

```bash
# Install dev dependencies
make dev-install

# Run tests
make test

# Run tests with coverage
make test-cov

# Lint
make lint

# Format
make format

# Review a sample diff
make review-sample
make review-security-sample
```

---

## License

MIT — see [LICENSE](LICENSE).
