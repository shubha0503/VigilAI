# VigilAI

VigilAI is a safety and invariant verification platform for autonomous voice-agent conversations. It combines deterministic policy checks and contextual AI evaluation, produces traceable risk decisions, and provides compliance monitoring.

The current implementation includes a FastAPI backend, PostgreSQL persistence, an AI safety evaluation engine, asynchronous Celery processing, and a React/Vite compliance dashboard integrated through versioned APIs.

## Run the standalone safety demo

From the repository root, run this one command in PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File .\run-demo.ps1
```

The launcher checks for Python 3.12, creates `.venv` if needed, installs the exact pinned dependency set from `backend/requirements-lock.txt` only when it is missing or inconsistent, and runs the deterministic safety-engine demonstration. It evaluates a violating and a benign transcript, then changes a policy definition and shows how that changes matching. For each case it validates evidence and policy references, calculates risk, and prints all eight invariant checks. A successful run ends with `Overall result: PASS`; any failed invariant or expected behavior returns a non-zero exit code.

This standalone demonstration runs the existing `RuleEngine`, evidence traceability check, `score_findings`, and `check_evaluation_invariants` against in-memory sample policies and transcripts. It does not start the full application or dashboard and does not require PostgreSQL, Redis, Celery, Docker, `.env` configuration, or an LLM API. The full FastAPI/PostgreSQL/Redis-backed setup is documented separately below.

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
- `database/seed_data/` — safe local development seed data.
- `data/` — project datasets and synthetic transcripts.
- `benchmarks/` — Locust scenarios and measured performance results.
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

The API runs at `http://127.0.0.1:8000`. Swagger UI is at `/docs`; ReDoc is at `/redoc`.

`DEBUG=true` enables debug-level application logging. Unexpected error responses remain sanitized and do not include tracebacks.

Available endpoints:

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

See [`docs/frontend-integration.md`](docs/frontend-integration.md) for query parameters and response schemas. The API currently has no authentication or authorization, so keep transcript and policy routes behind a trusted development boundary.

## Background evaluation processing

The API sends only a call UUID to Celery. The worker loads the transcript and active policy versions from PostgreSQL, invokes the existing evaluation orchestrator, and writes the evaluation, violations, and task completion audit marker within one database transaction. Redis is used as the Celery broker, result backend, and a short-lived duplicate submission lock. JSON is the only accepted task/result serializer. When Redis is not configured, the API starts normally and returns `503` for evaluation submissions.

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

The call must already exist in the database. From PowerShell, submit its UUID:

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

The React/Vite dashboard integrates with calls, evaluations, violations, policies, analytics, health, system metadata, and task status endpoints. Copy `frontend/.env.example` to `frontend/.env` if you need to change the API URL. `VITE_API_BASE_URL` is the API origin (`http://127.0.0.1:8000`); the client appends the backend's `/api/v1` prefix.

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. For an optimized production bundle, run `npm run build`. Run FastAPI and Redis/Celery as described above for evaluation submission and monitoring. The calls, evaluation, violation, policy, and analytics pages use real database-backed APIs. See [`docs/frontend-integration.md`](docs/frontend-integration.md) for endpoint contracts. Transcript access is exposed only through call detail/transcript routes; add authentication and authorization before exposing the API beyond a trusted development environment.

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

## AI and safety engine

The evaluation flow loads policy rows and filters to active versions, runs deterministic rules, optionally requests structured LLM findings, validates every quote against the original transcript, checks invariants, calculates a score, then persists an evaluation and pending-review violations inside a savepoint. The caller owns the outer transaction. LLM failures are visible in `llm_evaluation_status` and do not discard deterministic findings. Unsupported LLM evidence rejects that LLM batch; it never becomes a violation. LLM findings cannot replace a deterministic finding with the same policy and evidence span.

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

Tests use synthetic transcripts and a fresh temporary SQLite database per database test; they never read `DATABASE_URL`. No existing or production database is touched. LLM transport tests use local HTTPX mocks. From the repository root:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pytest backend\tests -q
```

## Deterministic engine benchmark

Run the reproducible local rule-engine benchmark from the repository root:

```powershell
.\.venv\Scripts\python.exe benchmarks\benchmark_engine.py --calls 1000 5000 10000 --seed 1729
```

The script validates expected findings, evidence offsets, policy references, and risk-score bounds, then writes actual measurements to `benchmarks/results.json`. See [`benchmarks/README.md`](benchmarks/README.md) for the latest recorded results and their limits. These measurements cover in-process deterministic rules and scoring only; they do not establish end-to-end capacity for PostgreSQL, Redis, Celery, an LLM provider, or concurrent production workers.

## Configuration and secrets

`.env.example` contains configuration names and non-secret placeholders. Copy it to `.env` and adjust local values as needed. `.env` is ignored by Git and must not be committed. The system information endpoint exposes only the application name, version, and environment; the database URL is held as a secret setting and is never included in API responses or logs.

