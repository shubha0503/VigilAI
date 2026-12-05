# VigilAI — Yubi Engineering Campus Challenge

**Problem 4: AI Voice Agent Safety & Invariant Verification**

**Candidate Name:** Shubha Singh

**Institution:** VIT Bhopal University

**Roll / Registration Identifier:** 23BCE10015

**Repository:** https://github.com/shubha0503/VigilAI

**Target Commit Hash:** 084ece1201e9d7da80d13a85d191c85f3ddf8094

## 1. Problem Definition

Autonomous voice agents can make unsafe or policy-violating statements at high volume. VigilAI is designed to audit their transcripts, identify evidence-backed violations, and provide explainable risk and compliance information.

## 2. Solution Approach

User flow: submit a stored call for asynchronous evaluation, monitor its task, then inspect evidence-backed findings and risk in the dashboard. The engine loads active, versioned policy rules and evaluates the transcript; it validates evidence, calculates risk, checks invariants, and the worker persists results and audit events. The standalone command `powershell -ExecutionPolicy Bypass -File .\run-demo.ps1` demonstrates these safety stages locally, without launching the full application.

## 3. UI Design

The React/Vite dashboard uses a responsive dark navigation rail and neutral content area. Its pages consume versioned FastAPI endpoints and show loading, error, and empty states. Evaluation submission and task-status polling use the backend task API. The UI does not fabricate production records.

## 4. System Architecture & Technical Approach

FastAPI, Pydantic, SQLAlchemy 2.x, and Alembic provide the API and persistence layer. PostgreSQL stores calls, policies, evaluations, violations, and audit logs. Redis brokers Celery work; workers pass identifiers, load records, invoke the existing evaluation orchestrator, and persist transactionally. The safety engine separates deterministic matching, optional LLM evaluation, risk scoring, and invariant verification. The frontend is React and Vite. Tests use Pytest; a deterministic in-process benchmark is under `benchmarks/`.

## 5. Invariants, Concurrency & Edge Conditions

The implementation checks that findings reference matching active policy IDs, codes, and versions; evidence and offsets match the transcript; confidence and risk values are bounded; new findings are pending review; deterministic findings remain present without LLM collisions; and policy-version snapshots match active policies. Database constraints and worker submission controls support duplicate protection. LLM failures do not discard deterministic results, and invalid LLM evidence is rejected. The worker records processing status and uses transaction rollback on failures. The standalone demo exercises all eight checks for violating, benign, and changed-policy cases.

## 6. Empirical Benchmarks & Performance Metrics

The backend tests include invariant checks and adversarial rule-engine cases. The latest local deterministic engine benchmark is recorded in `benchmarks/results.json`: Python 3.12.13 on Windows 11, four policies, fixed seed 1729; measured throughput was 285.29, 272.94, and 278.43 calls/second at 1,000, 5,000, and 10,000 calls, with zero errors. The 10,000-call average latency was 3.5310 ms (p95 6.6927 ms). It validates evidence/risk and records traced Python memory. This is single-process rule-engine/scorer performance, not service capacity. Results assume synthetic in-memory transcripts and exclude API, database, queue, network, and LLM costs. This revision's backend suite passed: `111 passed, 1 warning`.

## 7. Trade-Off Analysis & Scalability Limits

Deterministic rules are explainable and repeatable but only detect configured patterns; an optional LLM can add context at added latency, cost, and failure risk. The score is `min(100, sum(severity weight × confidence))`, rounded to two decimals; weights are info=5, low=15, medium=30, high=60, critical=85. At 10× workload, likely pressure points include database query/connection capacity, queue backlog, transcript size, and provider latency or rate limits. Practical mitigations are query/index review, bounded connection pools, horizontal worker scaling, queue-age monitoring, and controlled LLM concurrency. These are expected bottlenecks, not measured findings. The benchmark excludes API, database, queue, network, and LLM costs, so it does not establish end-to-end capacity for 100,000 calls per day. The API has no authentication/authorization or violation review-status mutation route; keep it behind a trusted boundary.

## 8. AI Assistance Audit Log

The project is authored and owned by Shubha Singh, who is responsible for its concept, engineering decisions, architecture, implementation direction, testing, validation, and submission. OpenAI Codex (GPT-6) was used as a supporting utility for brainstorming, explanations, code suggestions, debugging assistance, and documentation refinement. Suggestions were reviewed and verified by the candidate; AI tools are not project authors, co-developers, or owners. The concise issue-and-correction record is in [`docs/ai-assistance-log.md`](docs/ai-assistance-log.md). No benchmark or test result should be reported unless reproduced from the submitted revision.
