# VigilAI API integration map

All `/api/v1` routes below are served by the existing FastAPI application. List endpoints use the shared response envelope:

```json
{"items": [], "page": 1, "page_size": 20, "total": 0, "pages": 0}
```

Pages are one-based; `page_size` is limited to 100. Empty tables return an empty `items` list and `pages: 0`.

| Method and endpoint | Request contract | Response contract | Database / service | Frontend consumer |
| --- | --- | --- | --- | --- |
| `GET /` | None | `RootResponse`: `message` | None | API reachability fallback |
| `GET /health`, `GET /api/v1/health` | None | `HealthResponse`: `status`, `version` | Settings only | Top navigation API status |
| `GET /api/v1/system/info` | None | `SystemInfoResponse`: `application_name`, `version`, `environment` | Settings only | Overview environment label |
| `GET /api/v1/calls` | `page`, `page_size`, `search`, `call_status`, `agent_id` | `Page[CallRead]`: call and agent metadata, evaluation count | `Call`, `Agent`, aggregate count from `Evaluation` | Calls inventory and search |
| `GET /api/v1/calls/{call_id}` | UUID path parameter | `CallDetail`: `CallRead` fields plus transcript | `Call`, `Agent`, `Evaluation` count | Calls detail/transcript view |
| `GET /api/v1/calls/{call_id}/transcript` | UUID path parameter | `CallTranscript`: `call_id`, `transcript` | `Call` | Transcript retrieval contract |
| `POST /api/v1/evaluations` | `EvaluationTaskRequest`: `{ "call_id": "<UUID>" }` | HTTP 202, `EvaluationTaskSubmission`: `task_id`, `call_id`, `state`, `duplicate` | `Call`; Redis lock and Celery broker | Calls “Evaluate” action |
| `GET /api/v1/evaluations` | `page`, `page_size`, `evaluation_status`, `risk_level`, `call_id` | `Page[EvaluationListItem]`: status, risk, policy snapshot, violation count, timestamps | `Evaluation`, `Call`, aggregate `Violation` count | Overview and evaluation history |
| `GET /api/v1/evaluations/tasks/{task_id}` | Celery task ID | `EvaluationTaskStatus`: `task_id`, `state`, `progress`, `evaluation_id`, safe `result`, sanitized `error` | Celery result backend | Evaluation task monitor |
| `GET /api/v1/evaluations/{evaluation_id}` | UUID path parameter | `EvaluationDetail`: evaluation fields and exact `violations` evidence | `Evaluation`, `Call`, `Violation`, `Policy` | Evaluation detail after task completion |
| `GET /api/v1/violations` | `page`, `page_size`, `severity`, `category`, `review_status`, `search`, `call_id` | `Page[ViolationRead]` | `Violation`, `Evaluation`, `Policy`, `Call` | Violation explorer and filters |
| `GET /api/v1/violations/{violation_id}` | UUID path parameter | `ViolationRead`, including evidence text and character offsets | `Violation`, `Evaluation`, `Policy`, `Call` | Violation detail view |
| `GET /api/v1/policies` | `page`, `page_size`, `search`, `category`, `severity`, `active`, `policy_code` | `Page[PolicyRead]`; each row is an immutable version | `Policy` | Policy library and filters |
| `GET /api/v1/policies/{policy_id}` | UUID path parameter | `PolicyRead` | `Policy` | Policy definition view |
| `GET /api/v1/policies/{policy_code}/versions` | `page`, `page_size` | `Page[PolicyRead]` | `Policy` | Policy version history |
| `GET /api/v1/analytics/summary` | Optional ISO datetime `start_date`, `end_date` (half-open range) | `AnalyticsSummary`: totals, average score, risk/status/severity/category buckets | SQL aggregates over `Call`, `Evaluation`, `Violation` | Overview KPIs/charts and Analytics |

List and aggregate reads execute in SQL and use pagination or grouped counts; the API does not send entire tables to the browser. Call list rows exclude transcript text. The transcript is returned only by explicit call detail/transcript requests. Errors use the shared sanitized `ErrorResponse`; task status never returns exception strings or tracebacks.

## Evaluation workflow

1. Calls page fetches a paginated call list and the selected call detail.
2. The user reviews the persisted transcript and selects **Evaluate call**.
3. The frontend submits only `call_id` and waits for the backend's HTTP 202 response before reporting acceptance.
4. The returned `task_id` is saved in browser local storage and polled every four seconds while queued/running/retrying.
5. On `SUCCESS`, the frontend reads `evaluation_id` and fetches `/evaluations/{evaluation_id}`.
6. Evaluation detail shows persisted risk score/level, component states, policy snapshot, violation evidence spans, confidence, source, and review status.
7. Polling stops on terminal task states. A user can manually track another task ID on the Evaluations page.

## Boundaries and future work

- There is no review-status mutation route. The dashboard displays status and evidence but cannot confirm or dismiss a finding.
- No authentication or authorization layer exists. Transcript and policy detail routes must remain behind a trusted boundary until access control is added.
- Analytics are live SQL aggregates. At substantially higher traffic, query plans and indexes should be measured; no cache or materialized view is introduced in this milestone.
