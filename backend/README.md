# Placement Copilot Backend

FastAPI backend for **AI Placement & Career Co-Pilot: A Multi-Agent System for Personalized Career Readiness** (Phase 1: Foundation + Phase 2: Database & Secure Authentication + Phase 3: Resume Processing & Profiler Agent).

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

Copy `.env.example` to `.env` and fill in values for your environment:

```bash
cp .env.example .env
```

Key variables:
- `APP_NAME`, `APP_VERSION`, `APP_ENV`, `DEBUG`, `LOG_LEVEL`
- `HOST`, `PORT`
- `CORS_ORIGINS` (defaults to `http://localhost:5173,http://127.0.0.1:5173` for the Vite frontend)
- `DATABASE_URL` (PostgreSQL recommended: `postgresql+psycopg://postgres:postgres@localhost:5432/placement_copilot`; SQLite `sqlite:///./app.db` works for local development without a Postgres server)
- `DATABASE_ECHO` (`false` by default)
- `JWT_SECRET_KEY` (required in production: at least 32 random characters; never commit real secrets)
- `JWT_ALGORITHM` (`HS256`)
- `ACCESS_TOKEN_EXPIRE_MINUTES` (`60`)
- `REMEMBER_TOKEN_EXPIRE_DAYS` (`7`)

## 4. Database Setup & Migrations (Alembic)

Create the PostgreSQL database (or use SQLite in `.env` for local dev), then apply migrations from `backend/`:

```bash
alembic upgrade head
```

To generate a new migration after model changes:

```bash
alembic revision --autogenerate -m "describe change"
```

## 5. Backend Startup

Start the FastAPI server with Uvicorn from `backend/` (with `.venv` activated):

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Or run the module directly:

```bash
python -m app.main
```

## 6. Swagger & OpenAPI Documentation

Once the server is running:
- Health Check: `GET http://127.0.0.1:8000/api/health`
- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`

## 7. Authentication API Examples

### Sign Up (`POST /api/auth/signup`)
Accepts `fullName` (camelCase from frontend) or `full_name`:
```bash
curl -X POST http://127.0.0.1:8000/api/auth/signup \
  -H "Content-Type: application/json" \
  -d '{"fullName":"Asha Patel","email":"asha@example.com","password":"StrongPassword123"}'
```

### Log In (`POST /api/auth/login`)
```bash
curl -X POST http://127.0.0.1:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"asha@example.com","password":"StrongPassword123","remember":false}'
```

### Current User (`GET /api/auth/me`)
```bash
curl http://127.0.0.1:8000/api/auth/me \
  -H "Authorization: Bearer <access_token>"
```

### Log Out (`POST /api/auth/logout`)
Revokes the current JWT token's `jti` in `revoked_tokens`:
```bash
curl -X POST http://127.0.0.1:8000/api/auth/logout \
  -H "Authorization: Bearer <access_token>"
```

## 8. Frontend Compatibility Notes

- `frontend/src/services/auth.js` is currently a stub (`unavailable()`) and has not been wired to HTTP requests yet.
- `frontend/src/components/auth/AuthForm.jsx` sends `{ fullName, email, password }` on signup and `{ email, password, remember }` on login, which `POST /api/auth/signup` and `POST /api/auth/login` both support.
- `AuthForm.jsx` also includes a password-reset UI (`authService.resetPassword({ email })`), which is outside Phase 2 scope and not yet implemented on the backend.
- When wiring `frontend/src/services/auth.js` later, it will need to store/attach the `Authorization: Bearer <access_token>` header from `/api/auth/login` and `/api/auth/signup` when calling `/api/auth/me` and `/api/auth/logout`.

## 9. Testing Commands

Run the full isolated test suite from `backend/`:

```bash
.venv/bin/pytest -v
```

## 10. Module Structure & Ownership

| Module | Purpose | Owner |
| --- | --- | --- |
| `app/api/` | FastAPI routers and HTTP endpoints | TBD (pending `ARCHITECTURE.md`) |
| `app/auth/` | JWT authentication, bcrypt hashing, and user dependencies | Phase 2 Implemented |
| `app/database/` | SQLAlchemy 2.0 models, engine, and session lifecycle | Phase 2 Implemented |
| `app/resume/` | Resume upload & parsing pipeline (Phase 3+) | TBD |
| `app/market/` | Job market research & APIs (Phase 3+) | TBD |
| `app/agents/` | Multi-agent orchestration & prompts (Phase 3+) | TBD |
| `app/intelligence/` | Skill matching & gap scoring (Phase 3+) | TBD |
| `app/workflow/` | End-to-end analysis workflow (Phase 3+) | TBD |
| `app/schemas/` | Shared Pydantic data contracts (pending `DATA_CONTRACTS.md`) | Shared |
| `tests/` | Isolated unit and API tests | Shared |
