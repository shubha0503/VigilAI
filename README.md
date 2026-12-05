# VigilAI

VigilAI is my entry for Problem 4 of the Yubi Engineering Campus Challenge. It helps review voice-agent transcripts for policy and safety issues. Deterministic rules identify configured phrases; an optional LLM can add a contextual check. Findings retain transcript evidence so a reviewer can see what triggered them.

The project includes a FastAPI API, PostgreSQL storage, a React/Vite dashboard, and a Celery worker for evaluations. The standalone demo below exercises the local rule engine only. It does not start or populate the full application.

## Run the standalone safety demo

From the repository root, run this one command in PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File .\run-demo.ps1
```

The launcher uses Python 3.12 and the pinned dependencies in `backend/requirements-lock.txt`. It creates `.venv` if needed, then runs four small examples: a violation, a benign transcript, and two cases showing how a changed policy changes the match. Each case prints its evidence, risk score, and invariant results. The command exits with a non-zero status if a check fails.

The demo calls the project's existing `RuleEngine`, scorer, and invariant checker with in-memory policies and transcripts. It needs no database, Redis, Celery, Docker, `.env` file, or LLM API. The API and worker setup is described below.

## Project structure

- `frontend/` — React and Vite compliance dashboard, API client, task polling, and styles.
- `backend/app/api/` — root, health, and versioned FastAPI routes.
- `backend/app/core/` — environment-backed settings, exception handling, and SQLAlchemy engine/session setup.
- `backend/app/models/` — SQLAlchemy 2.x models and shared Alembic metadata.
- `backend/app/schemas/` — Pydantic request and response models.
- `backend/app/services/` — application workflows, analytics aggregation, and task orchestration.
- `backend/app/repositories/` — transactional create/read operations grouped by entity.
- `backend/app/ai_engine/` — contextual LLM evaluation and deterministic policy checks.
- `backend/app/workers/` — asynchronous background task definitions.
- `backend/tests/` — backend unit and integration tests.
- `database/migrations/` — schema migration files.
- `database/seed_data/` — reserved for seed data; no call seed script is currently provided.
- `data/` — project datasets and synthetic transcripts.
- `benchmarks/` — deterministic engine benchmark and its recorded results.
- `docs/` — architecture, decisions, and development notes.

## Run the backend locally (Windows PowerShell)

Use Python 3.12, then run these commands from the repository root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements-lock.txt
Copy-Item .env.example .env
Set-Location backend
python -m uvicorn app.main:app --reload
```

The API is available at `http://127.0.0.1:8000`. Its interactive docs are at `/docs` and `/redoc`.

`DEBUG=true` enables debug-level application logging. Unexpected error responses remain sanitized and do not include tracebacks.

The API currently supports these main routes:

- `GET /` — welcome message.
- `GET /health` — service health and version.
- `GET /api/v1/health` — versioned service health.
- `GET /api/v1/system/info` — public application name, version, and environment.
- `GET /api/v1/calls` — paginated call list with search and filters.
- `GET /api/v1/calls/{call_id}` and `GET /api/v1/calls/{call_id}/transcript` — call detail and explicit transcript retrieval.
- `GET /api/v1/evaluations` and `GET /api/v1/evaluations/{evaluation_id}` — evaluation history and detail.
- `POST /api/v1/evaluations` — enqueue an evaluation for a stored `call_id` (requires Redis configuration).
- `GET /api/v1/evaluations/tasks/{task_id}` — inspect sanitized Celery task status.
- `GET /api/v1/violations` and `GET /api/v1/violations/{violation_id}` — violation list and detail.
- `GET /api/v1/policies`, `GET /api/v1/policies/{policy_id}`, and `GET /api/v1/policies/{policy_code}/versions` — policy versions and history.
- `GET /api/v1/analytics/summary` — database-backed summary statistics.

The API does not currently have authentication or authorization. Keep it on a trusted development network; its call and policy routes can return sensitive transcript and policy information.

## Background evaluation processing

When an evaluation is submitted, the API sends a call UUID to Celery. The worker loads the transcript and active policy versions from PostgreSQL, calls the existing orchestrator, and saves the result and audit event in a database transaction. Redis carries the task and result data and helps suppress duplicate submissions. Task messages use JSON. If Redis is not configured, the API can still start, but evaluation submissions return `503`.

### Start Redis and the worker (Windows development)

Start the repository's local Redis service, then copy `.env.example` to `.env` if needed. Configure `CELERY_BROKER_URL` and `CELERY_RESULT_BACKEND` there; the example uses `redis://localhost:6379/0` and database 1. Keep credentials in `.env`, which Git ignores. From the repository root:

```powershell
docker compose up -d redis
```

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Start a worker in a second window. On Windows, Celery's default prefork pool is not supported reliably; use its single-process `solo` pool for local development:

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m celery -A app.workers.celery_app:celery_app worker --loglevel=INFO --pool=solo --concurrency=1
```

`solo` is intended for local development and serially processes work. For concurrent deployments, run Celery in a supported Linux container/host with a process pool and scale worker instances based on measured throughput.

### Submit and inspect an evaluation

The call must already be stored in PostgreSQL. There is no call-ingestion API or seed command in this project yet, so the dashboard and submission endpoint will remain empty until calls are added through a supported ingestion process. The standalone demo does not write to the database. Once a call exists, submit its UUID from PowerShell:

```powershell
$body = @{ call_id = "00000000-0000-0000-0000-000000000000" } | ConvertTo-Json
$submission = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/evaluations -ContentType "application/json" -Body $body
$submission
```

The response is `202 Accepted` and includes the `task_id`. Repeated submissions while the first is queued or running return that same task ID. Check its state with:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/evaluations/tasks/$($submission.task_id)"
```

The status endpoint returns state, progress when available, and a safe evaluation reference. Error responses never include Celery tracebacks or transcript text.

## Frontend dashboard (Windows PowerShell)

The dashboard reads calls, evaluations, violations, policies, analytics, health, system information, and task status from the API. To use a different API origin, copy `frontend/.env.example` to `frontend/.env` and set `VITE_API_BASE_URL`; the client adds `/api/v1` to that origin.

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. Run `npm run build` to create the production bundle. Evaluation submission and task monitoring also need the API, PostgreSQL, Redis, and a Celery worker. All dashboard counts come from the API; no demo metrics are inserted in the browser. Transcript text is available through call-detail routes, so add authentication before exposing the service outside a trusted development environment.

## Database design

PostgreSQL stores agents, calls, policies, evaluations, violations, and audit logs. UUID keys and database constraints protect relationships and duplicate-call handling. Policy versions are immutable and unique by policy code and version. Each evaluation records the policy versions it used. A violation keeps character offsets, and the repository checks that its evidence matches the saved transcript before writing it. JSON fields use PostgreSQL JSONB.

Repositories flush changes inside a caller-owned transaction. That lets related records commit or roll back together. Alembic manages schema changes; the API does not create tables at startup.

## Configure PostgreSQL (Windows PowerShell)

Install PostgreSQL and make sure its service is running. The commands below create a database named `vigilai_db`; they do not delete or reset an existing one. Check whether that name is already in use first:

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

## AI and safety engine

For a stored call, the evaluator loads active policy versions and runs the deterministic rules. If configured, it also asks the LLM for structured findings. Evidence is checked against the saved transcript before the invariant checks and risk score are accepted. The evaluation and pending-review violations are then persisted transactionally. An LLM error does not remove rule-engine findings, and unsupported LLM evidence cannot become a violation.

### Policy definition format

`policies.policy_definition` uses the versioned `vigilai.rule-set/v1` format. Each policy row provides its own category and severity; each rule definition provides matching behavior. The Pydantic rule model validates built-in keyword and regular-expression types. Additional matcher types can be registered without changing the engine loop.

```json
{
  "format": "vigilai.rule-set/v1",
  "rules": [
    {
      "id": "financial-guarantee-phrases",
      "type": "keyword",
      "terms": ["guaranteed profit", "risk-free return"],
      "case_sensitive": false,
      "whole_word": false,
      "confidence": 0.98,
      "explanation": "The agent promised a financial outcome."
    }
  ]
}
```

Keyword rules use escaped literal matches. Regex rules use `type: "regex"`, a `pattern`, and optional `IGNORECASE`, `MULTILINE`, or `DOTALL` flags. Evidence offsets are zero-based, end-exclusive Python character positions into the saved transcript.

### Risk score

For each finding, points are `severity_weight × confidence`. Weights are info=5, low=15, medium=30, high=60, critical=85. The aggregate is `min(100, sum(points))`, rounded to two decimal places. No findings (or a zero score) produces `none`; scores above zero and below 25 are `low`; 25–49.99 are `medium`; 50–74.99 are `high`; 75–100 are `critical`. The scorer does not accept an LLM-provided aggregate score.

### Optional LLM configuration

Leave `LLM_PROVIDER` and `LLM_API_KEY` empty for deterministic-only operation. The current adapter supports `LLM_PROVIDER=openai_compatible`; set `LLM_MODEL` and `LLM_API_KEY`, and optionally `LLM_API_BASE_URL` and `LLM_TIMEOUT_SECONDS`. The adapter requests a Pydantic-derived JSON schema and treats timeouts, provider errors, and malformed output as failed LLM component status. Unit tests use HTTPX mock transports and never call an external provider. When configured, the transcript and active policy context are sent to that provider.

## Run the full backend test suite

The tests use synthetic transcripts and create a temporary SQLite database when a test needs persistence. They do not use the configured `DATABASE_URL` or contact an LLM provider. From the repository root:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pytest backend\tests -q
```

## Deterministic engine benchmark

Run the reproducible local rule-engine benchmark from the repository root:

```powershell
.\.venv\Scripts\python.exe benchmarks\benchmark_engine.py --calls 1000 5000 10000 --seed 1729
```

The script checks findings, evidence offsets, policy references, and risk-score limits. It writes the measured results to `benchmarks/results.json`. See [`benchmarks/README.md`](benchmarks/README.md) for the run details. These numbers cover only the in-process rule engine and scorer; they do not measure API, database, queue, LLM, or concurrent worker performance.

## Configuration and secrets

`.env.example` lists the settings the application can read and uses placeholders, not credentials. Copy it to `.env` for local work; Git ignores `.env`, so do not add it to a commit. The public system-info route returns the app name, version, and environment, not the database URL.

