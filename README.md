# VigilAI

VigilAI is a planned safety and invariant verification platform for autonomous voice-agent conversations. It will combine deterministic policy checks and contextual AI evaluation, produce traceable risk decisions, and support compliance analytics.

The current milestones provide a FastAPI backend foundation and a PostgreSQL-oriented persistence layer with versioned safety policies, traceable evaluations, migrations, and isolated database tests. Transcript processing, AI evaluation, workers, and frontend code remain out of scope.

## Project structure

- `frontend/` — future React and Vite compliance dashboard.
- `backend/app/api/` — root, health, and versioned FastAPI routes.
- `backend/app/core/` — environment-backed settings, exception handling, and SQLAlchemy engine/session setup.
- `backend/app/models/` — SQLAlchemy 2.x models and shared Alembic metadata.
- `backend/app/schemas/` — Pydantic request and response models.
- `backend/app/services/` — application workflows and orchestration.
- `backend/app/repositories/` — transactional create/read operations grouped by entity.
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

## Database design

The persistence layer has six tables: `agents`, `calls`, `policies`, `evaluations`, `violations`, and `audit_logs`. UUID keys and explicit constraints protect relationships and idempotency. A unique `external_call_id` constraint prevents duplicate call rows; retries return the existing call. Policy versions use a unique `(policy_code, policy_version)` pair and are inserted as immutable rows. Evaluation snapshots retain the exact policy UUID/version used, and violations store character offsets whose evidence is checked against the original transcript before insert. JSON columns compile to PostgreSQL JSONB.

Repositories flush changes inside the caller's transaction. Callers own commit/rollback boundaries, so multiple related inserts can be handled atomically. Alembic owns schema changes; production startup does not call `metadata.create_all()`.

## Configure PostgreSQL (Windows PowerShell)

Install PostgreSQL locally and ensure its service is running. This project creates a new database named `vigilai_db`; it does not drop, reset, or reuse another database. First check whether that exact database already exists:

```powershell
psql -U postgres -h localhost -l
```

If `vigilai_db` does not exist, create it. If it already exists, do not run this milestone's migrations against that database; choose a new empty local database name and use that name in `.env` instead.

```powershell
psql -U postgres -h localhost -c "CREATE DATABASE vigilai_db;"
```

Copy `.env.example` to `.env` only if `.env` does not already exist, then replace `YOUR_PASSWORD` locally. Do not commit `.env`. From the repository root, activate the project environment, install the pinned requirements, and apply migrations:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
python -m alembic -c backend\alembic.ini upgrade head
```

Verify the resulting schema:

```powershell
psql -U postgres -h localhost -d vigilai_db -c "\dt"
psql -U postgres -h localhost -d vigilai_db -c "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' ORDER BY table_name;"
```

Alembic downgrades intentionally remove schema objects. Only use a downgrade against a disposable local test database, never a shared, production, or personal database.

## Database tests

The automated tests use a fresh temporary SQLite file for each database test and never read `DATABASE_URL`, so they cannot connect to a personal or production PostgreSQL database. PostgreSQL-specific URL handling, UUIDs, and JSONB are retained in the model/migration dialect. To run the full suite from the repository root:

```powershell
.\.venv\Scripts\Activate.ps1
Set-Location backend
python -m pytest tests -q
```

## Run backend tests

In a second PowerShell window, from the repository root:

```powershell
.\.venv\Scripts\Activate.ps1
Set-Location backend
python -m pytest tests -q
```

## Configuration and secrets

`.env.example` contains configuration names and non-secret placeholders. Copy it to `.env` and adjust local values as needed. `.env` is ignored by Git and must not be committed. The system information endpoint exposes only the application name, version, and environment; the database URL is held as a secret setting and is never included in API responses or logs.

