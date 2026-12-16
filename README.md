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
