# Placement Copilot Backend

FastAPI backend for **AI Placement & Career Co-Pilot: A Multi-Agent System for Personalized Career Readiness** (Phase 1: Backend Foundation).

## 1. Virtual Environment Setup

Run all commands from the `backend/` directory:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
```

Or with `uv`:

```bash
cd backend
uv venv .venv
source .venv/bin/activate
```

## 2. Dependency Installation

```bash
pip install -r requirements.txt
```

Or with `uv`:

```bash
uv pip install -r requirements.txt
```

## 3. Environment Variable Configuration

Copy `.env.example` to `.env` and fill in values as needed for local development:

```bash
cp .env.example .env
```

Key variables:
- `APP_NAME`, `APP_VERSION`, `APP_ENV`, `DEBUG`, `LOG_LEVEL`
- `HOST`, `PORT`
- `CORS_ORIGINS` (defaults to `http://localhost:5173,http://127.0.0.1:5173` for the Vite frontend)
- Placeholder variables for Phase 2+ services (`DATABASE_URL`, `JWT_SECRET_KEY`, `UPLOAD_DIR`, `GEMINI_API_KEY`, `OPENAI_API_KEY`, `JOB_SEARCH_API_KEY`)

Never commit `.env` or real API keys.

## 4. Backend Startup

Start the FastAPI server with Uvicorn from `backend/`:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Or run the module directly:

```bash
python -m app.main
```

## 5. Swagger & OpenAPI Documentation

Once the server is running:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- OpenAPI JSON: `http://localhost:8000/openapi.json`
- Health Check: `GET http://localhost:8000/api/health`

## 6. Testing Commands

Run the test suite from `backend/`:

```bash
pytest
```

Or with verbose output:

```bash
pytest -v
```

## 7. Module Structure & Ownership

| Module | Purpose | Owner |
| --- | --- | --- |
| `app/api/` | FastAPI routers and HTTP endpoints | TBD (pending `ARCHITECTURE.md`) |
| `app/auth/` | Authentication & user session logic (Phase 2+) | TBD |
| `app/database/` | Database models & connection management (Phase 2+) | TBD |
| `app/resume/` | Resume upload & parsing pipeline (Phase 2+) | TBD |
| `app/market/` | Job market research & scraping/APIs (Phase 3+) | TBD |
| `app/agents/` | Multi-agent orchestration & prompts (Phase 3+) | TBD |
| `app/intelligence/` | Skill matching & gap scoring (Phase 3+) | TBD |
| `app/workflow/` | End-to-end analysis workflow (Phase 3+) | TBD |
| `app/schemas/` | Shared Pydantic data contracts (pending `DATA_CONTRACTS.md`) | Shared |
| `tests/fixtures/` | Synthetic JSON fixtures for contract tests | Shared |

