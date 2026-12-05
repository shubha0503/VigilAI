# VigilAI — Yubi Engineering Campus Challenge

**Problem 4: AI Voice Agent Safety & Invariant Verification**

- **Candidate Name:** Shubha Singh
- **Institution:** VIT Bhopal University
- **Roll / Registration Identifier:** 23BCE10015
- **Repository:** https://github.com/shubha0503/VigilAI
**Target Commit Hash:** 27d1ae77d02658c01095154964eed420a4b81dc0

## 1. Problem Definition

Voice agents can handle many conversations quickly, which makes it difficult to review every call for unsafe advice or policy violations. I built VigilAI to check stored transcripts, keep the evidence for each finding, and give reviewers a clear view of risk.

## 2. Solution Approach

An operator selects a stored call and submits it for evaluation. A Celery task processes it in the background. The dashboard shows the task state and, when it finishes, the evaluation, risk score, and evidence-backed findings. The current API has no call-ingestion route or seed command, so calls must already be in the database. The standalone demo is separate: it runs the safety checks locally and does not save records or start the dashboard.

## 3. UI Design

The React and Vite dashboard has six sections: Overview, Calls, Evaluations, Violations, Policies, and Analytics. It uses a dark navigation sidebar and a light workspace. The pages read real API data and show loading, error, or empty states when records are unavailable; they do not fill the dashboard with sample metrics.

## 4. System Architecture & Technical Approach

FastAPI and Pydantic handle the API and validation. SQLAlchemy and Alembic manage PostgreSQL records and schema changes. Redis carries Celery tasks; workers load a call and its active policy versions, run the existing evaluator, and persist the result transactionally. The safety engine combines deterministic rules with optional structured LLM output, risk scoring, and invariant checks. The frontend is React/Vite. Pytest covers the backend; a separate script measures the in-process rule engine.

## 5. Invariants, Concurrency & Edge Conditions

The invariant checker verifies policy IDs and versions, transcript evidence and offsets, confidence and risk bounds, pending review status, active policies, preservation of deterministic findings, and the policy-version snapshot. Database constraints and task submission controls help prevent duplicate work. If the LLM fails or returns unsupported evidence, deterministic findings remain available and invalid suggestions are not persisted. Worker errors roll back the database transaction. The standalone demo exercises all eight checks with violating, benign, and changed-policy examples.

## 6. Empirical Benchmarks & Performance Metrics

The recorded benchmark used Python 3.12.13 on Windows 11, four policies, a fixed seed of 1729, and `tracemalloc`. It processed 1,000, 5,000, and 10,000 synthetic transcripts at 285.29, 272.94, and 278.43 calls per second, respectively, with zero errors. For 10,000 calls, average latency was 3.5310 ms and p95 was 6.6927 ms. These measurements cover one local process running the deterministic engine and scorer; they exclude API, database, Redis/Celery, network, LLM, and concurrent-worker costs. The backend suite passed with `111 passed, 1 warning`; the warning is a Starlette/AnyIO deprecation notice.

## 7. Trade-Off Analysis & Scalability Limits

Rules are repeatable and easy to explain, but only catch patterns that policies describe. The optional LLM can interpret context, at the cost of extra latency, provider limits, and possible failures. Risk points are `severity weight × confidence`; the total is capped at 100 and rounded to two decimals. Weights are info=5, low=15, medium=30, high=60, and critical=85.

At ten times the benchmark workload, I would first watch database query and connection capacity, Celery queue age, transcript size, and LLM latency or rate limits. Likely mitigations include reviewing indexes and queries, bounding the connection pool, adding workers as the queue grows, and limiting LLM concurrency. These are expected pressure points, not measured bottlenecks. The local benchmark does not prove capacity for 100,000 calls a day. The API also needs authentication before it is exposed beyond a trusted development environment.

## 8. AI Assistance Audit Log

I, Shubha Singh, own this project and am responsible for its idea, architecture, engineering decisions, implementation direction, tests, validation, and submission. I used OpenAI Codex (GPT-6) as a supporting tool for explanations, brainstorming, code suggestions, debugging, and documentation edits. I reviewed and verified its suggestions; it is not the project’s author, co-developer, or owner. The issue-and-correction notes are in [`docs/ai-assistance-log.md`](docs/ai-assistance-log.md).
