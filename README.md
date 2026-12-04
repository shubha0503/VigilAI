# VigilAI

VigilAI is a planned safety and invariant verification platform for autonomous voice-agent conversations. It will combine deterministic policy checks and contextual AI evaluation, produce traceable risk decisions, and support compliance analytics.

This repository currently contains the project foundation only. Application behavior, dependencies, database migrations, frontend code, and worker services have not been implemented.

## Project structure

- `frontend/` — future React and Vite compliance dashboard.
- `backend/app/api/` — future FastAPI route definitions.
- `backend/app/core/` — shared settings, logging, and infrastructure configuration.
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

## Configuration and secrets

`.env.example` contains names and non-secret placeholders only. Copy it to `.env` for local configuration and replace values on your machine. `.env` is ignored by Git and must not be committed. No credentials are included in this repository.

## Current verification

This scaffold does not start application services yet. From PowerShell, inspect the tree and repository state with:

```powershell
Get-ChildItem -Force
Get-ChildItem -Directory -Recurse | Select-Object -ExpandProperty FullName
git status --short --branch
git check-ignore .env
```

The last command should identify `.env` as ignored. Backend and frontend run instructions will be added when those components are implemented.

