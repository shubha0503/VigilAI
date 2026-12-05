# AI Assistance Audit Log

VigilAI is authored and owned by Shubha Singh. The candidate is responsible for the project concept, engineering decisions, architecture, implementation direction, testing, validation, and final submission. OpenAI Codex (GPT-6) was used as a supporting utility for brainstorming, explanations, code suggestions, debugging assistance, and documentation refinement. Generated suggestions were reviewed and verified by the candidate. AI tools are not project authors, co-developers, or owners.

The entries below record selected issues encountered during assisted development and their verified corrections; they are not a claim that AI generated or owns the project.

| Date | Issue encountered during assisted development | Correction |
| --- | --- | --- |
| 2026-12-05 | The first submission draft used trailing-space Markdown hard breaks that `git diff --check` reported as whitespace errors. | Replaced those hard breaks with blank lines and reran the whitespace check. |
| 2026-12-05 | The first violation-list integration test found that the repository query referenced `Call.external_call_id` without importing the `Call` model. | Added the missing import and reran the read API tests; all eight passed. |
| 2026-12-05 | The first calls pagination fixture contained only one row, so its assertions did not prove page boundaries. | Added a second stored call and asserted distinct first/second page results. |
| 2026-12-04 | The first unexpected-error test used FastAPI TestClient's default `raise_server_exceptions=True`, which re-raised the handled exception instead of returning the sanitized HTTP response to the assertion. | Set `raise_server_exceptions=False` in that test so it validates the client-visible 500 response body. | 
| 2026-12-04 | The initial HTTP exception handler returned string `HTTPException.detail` values, which could expose sensitive exception text. | Replaced arbitrary details with fixed safe messages by status code and added a regression test. |
| 2026-12-04 | The `uv`-created virtual environment did not include `pip`, so the initial `python -m pip check` command could not run. | Installed `pip` into `.venv`; `pip check` now reports no broken requirements. |
| 2026-12-04 | Alembic's SQLite autogeneration rendered the PostgreSQL JSONB variant with an undefined `Text()` reference in the initial revision. | Replaced it with the dialect's default `postgresql.JSONB()` constructor, then verified PostgreSQL offline DDL and SQLite upgrade/downgrade. |
| 2026-12-04 | The initial unexpected-error log included exception tracebacks, which could carry connection context. | Changed the log record to include only the request method/path and exception class; added a test that error details stay out of logs. |
| 2026-12-04 | Two orchestrator test transcripts used “guarantee profit” while their synthetic policy matched “guaranteed profit.” | Updated the transcript fixtures to match the intended policy term; the engine’s no-match behavior was correct. |
| 2026-12-04 | Initial risk result schemas retained exact `Decimal` arithmetic but would serialize decimal fields as JSON strings. | Added Pydantic field serializers so externally returned score and contribution values are JSON numbers while calculations remain decimal-based. |
| 2026-12-04 | The existing `.env.example` database URL contained a credential-like password value. | Replaced it with the non-secret `YOUR_PASSWORD` placeholder while adding Redis broker and result backend defaults. |
| 2026-12-04 | The first Celery registration assertion compared the task proxy directly to the registry object, and a directly invoked Celery task re-raised the original error instead of scheduling a retry. | Resolve the task proxy for the registration assertion and mock `Task.retry` when testing retry scheduling outside a worker. |

