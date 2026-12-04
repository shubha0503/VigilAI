# VigilAI

VigilAI is a planned safety and invariant verification platform for autonomous voice-agent conversations. It will combine deterministic policy checks and contextual AI evaluation, produce traceable risk decisions, and support compliance analytics.

The current milestone provides a FastAPI backend foundation with public metadata and health endpoints, environment-based configuration, consistent errors, and API tests. Database integration, transcript processing, AI evaluation, workers, and frontend code are still out of scope.

## Project structure

- `frontend/` — future React and Vite compliance dashboard.
- `backend/app/api/` — root, health, and versioned FastAPI routes.
- `backend/app/core/` — environment-backed settings and centralized exception handling.
- `backend/app/models/` — database persistence models.
- `backend/app/schemas/` — Pydantic request and response models.
- `backend/app/services/` — application workflows and orchestration.
- `backend/app/repositories/` — database access layer.
- `backend/app/ai_engine/` — contextual LLM evaluation and deterministic policy checks.
- `backend/app/workers/` — asynchronous background task definitions.
- `backend/tests/` — backend unit and integration tests.
- `database/migrations/` — schema migration files.
- `database/seed_data/` — safe local development seed data.
- `data/` — project datasets and synthetic transcripts.
- `benchmarks/` — Locust scenarios and measured performance results.
- `docs/` — architecture, decisions, and development notes.

## Run the backend locally (Windows PowerShell)

Install Python 3.11 or newer, then run these commands from the repository root:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.txt
Copy-Item .env.example .env
Set-Location backend
python -m uvicorn app.main:app --reload
```

The API runs at `http://127.0.0.1:8000`. Swagger UI is at `/docs`; ReDoc is at `/redoc`.

`DEBUG=true` enables debug-level application logging. Unexpected error responses remain sanitized and do not include tracebacks.

Available endpoints:

- `GET /` — welcome message.
- `GET /health` — service health and version.
- `GET /api/v1/health` — versioned service health.
- `GET /api/v1/system/info` — public application name, version, and environment.

## Run backend tests

In a second PowerShell window, from the repository root:

```powershell
.\.venv\Scripts\Activate.ps1
Set-Location backend
python -m pytest tests -q
```

## Configuration and secrets

`.env.example` contains configuration names and non-secret placeholders. Copy it to `.env` and adjust local values as needed. `.env` is ignored by Git and must not be committed. The system information endpoint exposes only the application name, version, and environment.

