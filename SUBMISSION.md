# VigilAI — Yubi Engineering Campus Challenge

**Problem 4: AI Voice Agent Safety & Invariant Verification**

**Candidate Name:** Shubha Singh

**Institution:** VIT Bhopal University

**Roll / Registration Identifier:** 23BCE10015

**Repository:** https://github.com/shubha0503/VigilAI

**Target Commit Hash:** Pending final Git freeze

## 1. Problem Definition

Autonomous voice agents can make unsafe or policy-violating statements at high volume. VigilAI is designed to audit their transcripts, identify evidence-backed violations, and provide explainable risk and compliance information.

## 2. Solution Approach

The backend loads and validates transcripts for calls already stored in the database, evaluates active policy versions with deterministic rules and an optional structured-output LLM adapter, validates findings against transcript evidence, computes a risk score, checks invariants, and records results and audit events. An asynchronous API queues evaluations for Celery workers. The React dashboard presents backend-backed calls, evaluations, violations, policies, and analytics. The standalone demo runs with `powershell -ExecutionPolicy Bypass -File .\run-demo.ps1` without external services.

## 3. UI Design

The React/Vite dashboard uses a responsive dark navigation rail and neutral content area. Its pages consume versioned FastAPI endpoints and show loading, error, and empty states. Evaluation submission and task-status polling use the backend task API. The UI does not fabricate production records.

## 4. System Architecture & Technical Approach

FastAPI, Pydantic, SQLAlchemy 2.x, and Alembic provide the API and persistence layer. PostgreSQL stores calls, policies, evaluations, violations, and audit logs. Redis brokers Celery work; workers pass identifiers, load records, invoke the existing evaluation orchestrator, and persist transactionally. The safety engine separates deterministic matching, optional LLM evaluation, risk scoring, and invariant verification. The frontend is React and Vite. Tests use Pytest; Locust scenarios and a deterministic in-process benchmark are under `benchmarks/`.

## 5. Invariants, Concurrency & Edge Conditions

The implementation checks that findings reference matching active policy IDs, codes, and versions; evidence and offsets match the transcript; confidence and risk values are bounded; new findings are pending review; deterministic findings remain present without LLM collisions; and policy-version snapshots match active policies. Database constraints and worker submission controls support duplicate protection. LLM failures do not discard deterministic results, and invalid LLM evidence is rejected. The worker records processing status and uses transaction rollback on failures.

## 6. Empirical Benchmarks & Performance Metrics

The backend tests include invariant checks and adversarial rule-engine cases. The latest local deterministic engine benchmark is recorded in `benchmarks/results.json`; with four policies and seed 1729, measured throughput was 285.29, 272.94, and 278.43 calls/second at 1,000, 5,000, and 10,000 calls, with zero errors. The 10,000-call average latency was 3.5310 ms (p95 6.6927 ms). It validates evidence/risk and records traced Python memory. The full backend suite passed: `110 passed, 1 warning` using `python -m pytest backend\tests -q`. The warning is a Starlette/AnyIO deprecation notice.

## 7. Trade-Off Analysis & Scalability Limits

Deterministic rules are explainable and avoid external inference latency, while an optional LLM can add context-sensitive evaluation at added cost and failure risk. Redis/Celery moves evaluation off the request path, but the measured benchmark covers only single-process in-memory rule evaluation and scoring. It excludes database I/O, queue overhead, LLM calls, network latency, and concurrent workers; it therefore does not prove end-to-end capacity for 100,000 calls per day. The API has no authentication/authorization or violation review-status mutation route; keep it behind a trusted boundary. Production capacity requires deployment-level load tests and operational monitoring.

## 8. AI Assistance Audit Log

AI assistance issues and corrections are recorded in [`docs/ai-assistance-log.md`](docs/ai-assistance-log.md). The log includes test-fixture corrections, API integration fixes, safe error handling, and dependency/environment troubleshooting. No benchmark or test result should be reported unless reproduced from the submitted revision.
