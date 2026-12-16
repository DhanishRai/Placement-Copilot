This project is a placement copilot with multi agents that extracts the user's current status and skill and then checks the market needs and then compares it. And then it provides a complete roadmap for the user to develop or match hte industry level skillset.

## Local development

Use two PowerShell terminals starting in the repository root. The API was tested with Python 3.13.7.

### API

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --no-access-log
```

The public liveness check is `GET /api/health`. It reports the API process status only. OpenAPI is available at `/openapi.json`, with interactive documentation at `/docs` and `/redoc`. The startup command disables raw access logs. The application logs response status codes.

### Frontend

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open `http://127.0.0.1:5173`. Vite uses the local API at `http://127.0.0.1:8000/api` during development and same-origin `/api` in production. To override the base, copy `frontend/.env.example` to `frontend/.env.local`, set `VITE_API_BASE_URL` and restart or rebuild Vite. Vite variables are public.

The backend reads `FRONTEND_ORIGINS` from the process environment at startup. The example file documents its format. By default, it accepts the localhost and 127.0.0.1 origins on port 5173. For a Vite server running on port 5197, run the following in the backend terminal before starting Uvicorn.

```powershell
$env:FRONTEND_ORIGINS = 'http://127.0.0.1:5197,http://127.0.0.1:5173,http://localhost:5173'
```

To check connectivity from the Vite development page, run `import('/src/services/api.js').then(m => m.getHealth()).then(console.log)` in its browser console. To build the frontend, run `npm.cmd run build` from `frontend/`.

### PostgreSQL setup on Windows

From PowerShell, inspect the installed service and database inventory. PostgreSQL 18 is installed on this workstation. If stopped, an administrator can run `Start-Service postgresql-x64-18`.

```powershell
Set-Location D:\DEMO\backend
$pgBin = 'C:\Program Files\PostgreSQL\18\bin'
& "$pgBin\pg_isready.exe" -h localhost -p 5432
& "$pgBin\psql.exe" -X -h localhost -U postgres -d postgres
```

At the psql prompt run `\du` and `\l`. Reuse the assigned project role and database when present. For a fresh installation only, run each applicable command after confirming its target is absent. The password prompt avoids placing a password in SQL history.

```sql
CREATE ROLE career_app LOGIN;
\password career_app
CREATE DATABASE career_copilot OWNER career_app;
CREATE DATABASE career_copilot_test OWNER career_app;
\q
```

Set the URLs privately in the backend process environment. For the role and database names above, the following PowerShell prompts for the password and percent-encodes it. The service reads process variables directly. Replace the host, port and database names when using an existing deployment.

```powershell
$credential = Get-Credential -UserName career_app -Message 'PostgreSQL project role'
$pgUser = [uri]::EscapeDataString($credential.UserName)
$pgPassword = [uri]::EscapeDataString($credential.GetNetworkCredential().Password)
$env:DATABASE_URL = "postgresql+psycopg://${pgUser}:${pgPassword}@localhost:5432/career_copilot"
$env:TEST_DATABASE_URL = "postgresql+psycopg://${pgUser}:${pgPassword}@localhost:5432/career_copilot_test"
Remove-Variable pgPassword,credential
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m app.database.check
& "$pgBin\psql.exe" -X -h localhost -U career_app -d career_copilot
```

Inside psql use `\dn`, `SHOW search_path;` and `\dt *.*` to inspect existing schemas and tables. If present, inspect `\d+ users` and `SELECT version_num FROM alembic_version;`. Exit with `\q`. Review the migration and generated SQL.

```powershell
.\.venv\Scripts\python.exe -m alembic history
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic upgrade head --sql
```

For an empty project schema, apply the reviewed revision. For an existing users table or unfamiliar history, reconcile it with the owner before applying or stamping any revision.

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Integration tests require a dedicated PostgreSQL test database with permission to create schemas. Each test migrates a new schema inside an outer transaction and rolls it back. Without TEST_DATABASE_URL, pytest explicitly skips these cases. The internal database check exits nonzero on failure. The public API liveness endpoint stays independent of PostgreSQL.
## Backend authentication (Phase 6C)

From the backend terminal, configure the Phase 6B PostgreSQL environment and inspect the intended database before applying revision `0001_users`. Run the internal database check and `alembic current` as described above. The API reads settings from its process environment.

For an isolated local run, generate a private signing key in the same PowerShell terminal. The assignment captures the generated value without printing it.

```powershell
Set-Location D:\DEMO\backend
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
$env:JWT_SECRET_KEY = & .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
$env:ACCESS_TOKEN_EXPIRE_MINUTES = '15'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

For deployments, provision a stable, independently generated secret through backend secret management. All workers must use the same key. Rotation invalidates existing tokens. Use HTTPS outside local development.

### Swagger smoke test

1. Open `http://127.0.0.1:8000/docs` against a migrated development database. Under Authentication, execute `POST /api/auth/signup` with JSON fields `full_name`, `email` and `password` using a synthetic email and a private passphrase. Expect 201 and four public user fields.
2. Execute `POST /api/auth/login` using the same email and password. Expect 200. Copy the returned access token privately.
3. Use **Authorize** and enter only the token in the HTTPBearer field. Execute `GET /api/auth/me`; expect the registered user's public profile.
4. Clear the bearer value with Swagger's **Logout** control and execute `/me` again; expect 401. An incorrect login password also gives 401. Swagger logout clears the local credential. An issued token otherwise expires according to its original lifetime.

Run the backend suite with `TEST_DATABASE_URL` pointing to a dedicated test database using `.\.venv\Scripts\python.exe -m pytest -q --tb=line -p no:cacheprovider`. Tests generate their own signing keys. Current browser login/signup forms still use their Phase 5A adapters.
