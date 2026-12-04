# AI Assistance Audit Log

| Date | AI-generated issue | Correction |
| --- | --- | --- |
| 2026-12-04 | The first unexpected-error test used FastAPI TestClient's default `raise_server_exceptions=True`, which re-raised the handled exception instead of returning the sanitized HTTP response to the assertion. | Set `raise_server_exceptions=False` in that test so it validates the client-visible 500 response body. | 
| 2026-12-04 | The initial HTTP exception handler returned string `HTTPException.detail` values, which could expose sensitive exception text. | Replaced arbitrary details with fixed safe messages by status code and added a regression test. |
| 2026-12-04 | The `uv`-created virtual environment did not include `pip`, so the initial `python -m pip check` command could not run. | Installed `pip` into `.venv`; `pip check` now reports no broken requirements. |
| 2026-12-04 | Alembic's SQLite autogeneration rendered the PostgreSQL JSONB variant with an undefined `Text()` reference in the initial revision. | Replaced it with the dialect's default `postgresql.JSONB()` constructor, then verified PostgreSQL offline DDL and SQLite upgrade/downgrade. |
| 2026-12-04 | The initial unexpected-error log included exception tracebacks, which could carry connection context. | Changed the log record to include only the request method/path and exception class; added a test that error details stay out of logs. |

