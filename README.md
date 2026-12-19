# Career Co-Pilot

Career Co-Pilot is a React/Vite and FastAPI application for resume-based career preparation. It extracts resume evidence, compares technical skills with analyzed job postings, highlights skill gaps, and provides a prerequisite-ordered learning journey. The readiness score is a measure of resume-based skill coverage, not verified proficiency or placement probability.

The canonical code is in `frontend/` and `backend/`; shared architecture, contracts, contributor handoffs, and current verification status are in `docs/`. Offline fixtures are explicitly synthetic. Live Gemini/JSearch analysis is operator-gated and may fail strict provider evidence validation.

## Features

- Account signup/login and authenticated dashboard routes.
- PDF/DOCX resume analysis and a separately labelled sample-analysis path.
- Saved analysis history, market evidence, skill gaps, and a personalized roadmap.
- Persistent learning tasks and weekly assessments for authenticated users.
- Synthetic offline tests and demos that do not call external providers.



## Local development

Use two PowerShell terminals starting in the repository root. The API was tested with Python 3.13.7.

### API

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload --no-access-log
```

The public liveness check is `GET /api/health`. It reports the API process status only. OpenAPI is available at `/openapi.json`, with interactive documentation at `/docs` and `/redoc`. The startup command disables raw access logs. The application logs response status codes.

### Offline contributor demos

From `backend/`, the following canonical demo commands use synthetic fixtures by default and do not call external providers:

```powershell
.\.venv\Scripts\python.exe -m scripts.member2_demos.demo_profiler
.\.venv\Scripts\python.exe -m scripts.member2_demos.demo_job_market
.\.venv\Scripts\python.exe -m scripts.member2_demos.demo_market_research
```

Live options, where present, are explicit and may use provider quota. Review each script's help and the applicable data-processing gate before using them.

### Frontend

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open `http://127.0.0.1:5173`. Vite uses the local API at `http://127.0.0.1:8001/api` during development and same-origin `/api` in production. To override the base, copy `frontend/.env.example` to `frontend/.env.local`, set `VITE_API_BASE_URL` and restart or rebuild Vite. Vite variables are public.

The backend reads `FRONTEND_ORIGINS` from the process environment at startup. The example file documents its format. By default, it accepts the localhost and 127.0.0.1 origins on port 5173. For a Vite server running on port 5197, run the following in the backend terminal before starting Uvicorn.

```powershell
$env:FRONTEND_ORIGINS = 'http://127.0.0.1:5197,http://127.0.0.1:5173,http://localhost:5173'
```

To check connectivity from the Vite development page, run `import('/src/services/api.js').then(m => m.getHealth()).then(console.log)` in its browser console. To build the frontend, run `npm.cmd run build` from `frontend/`.

### MongoDB Atlas setup

1. Create an Atlas deployment and a database user with read/write access to the project database. Allow the API host's outbound IP under Network Access.
2. From the Atlas Drivers connection dialog, obtain the SRV URI. In `backend/`, copy `.env.example` to `.env` if that file is absent. Set `MONGODB_URI` privately, percent-encoding special characters in credentials, and set `MONGODB_DB_NAME=career_copilot`. Provision the existing `JWT_SECRET_KEY` privately. The process environment takes precedence over this file.
3. From the backend directory run `.\.venv\Scripts\python.exe -m app.database.check`. A successful ping verifies reachability. Starting FastAPI also checks the unique email index. Database-dependent requests return 503 if initialization fails. Correct the configuration or index issue and restart.
4. For integration tests set `TEST_MONGODB_URI` to a dedicated test deployment. Each test uses a fresh randomly named database. The test account needs permission to create those databases and indexes. The suite leaves synthetic databases on that deployment. Prefer a disposable local MongoDB instance for test runs.

Atlas setup reference: [Connect using a driver](https://www.mongodb.com/docs/atlas/driver-connection/).

### Existing PostgreSQL installations

Revision `0001_users` and its Alembic environment remain available under `backend/migrations/`. For historical inspection install `migrations/legacy/requirements.txt` in a separate environment and configure the original backend-only `DATABASE_URL`. The application uses MongoDB exclusively. See the Phase 6M entry in `docs/DEVELOPMENT_STATUS.md` before switching an installation with existing accounts.

## Backend authentication

For an isolated local run, generate a private signing key in the same PowerShell terminal. The assignment captures the generated value without printing it.

```powershell
Set-Location D:\DEMO\backend
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
$env:JWT_SECRET_KEY = & .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
$env:ACCESS_TOKEN_EXPIRE_MINUTES = '15'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --no-access-log
```

For deployments, provision a stable, independently generated secret through backend secret management. All workers must use the same key. Rotation invalidates existing tokens. Use HTTPS outside local development.

### Swagger smoke test

1. Open `http://127.0.0.1:8001/docs` against a migrated development database. Under Authentication, execute `POST /api/auth/signup` with JSON fields `full_name`, `email` and `password` using a synthetic email and a private passphrase. Expect 201 and four public user fields.
2. Execute `POST /api/auth/login` using the same email and password. Expect 200. Copy the returned access token privately.
3. Use **Authorize** and enter only the token in the HTTPBearer field. Execute `GET /api/auth/me`; expect the registered user's public profile.
4. Clear the bearer value with Swagger's **Logout** control and execute `/me` again; expect 401. An incorrect login password also gives 401. Swagger logout clears the local credential. An issued token otherwise expires according to its original lifetime.

Run the backend suite with `TEST_MONGODB_URI` pointing to a dedicated test deployment using `.\.venv\Scripts\python.exe -m pytest -q --tb=line -p no:cacheprovider`. Tests generate their own signing keys. The browser signup and login forms use these APIs. Signup returns to login, and the dashboard opens after /me verifies the token. Refreshing the page ends the in-memory session.
