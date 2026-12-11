# Echo Architecture (Phase 2)

## Monorepo Separation of Concerns

Echo separates presentation, browser observation, intelligence, orchestration, and deterministic browser execution into clear subsystems connected by authoritative Pydantic v2 and TypeScript contracts:

1. **Chrome Manifest V3 Extension (`extension/`)**:
   - Captures user-initiated interactions strictly on authorized local demonstration origins (`http://localhost:8080`, `http://127.0.0.1:8080`).
   - Persists recording session state in `chrome.storage.local` across MV3 service worker suspension.
   - Performs first-layer privacy sanitization, selector generation, and user review before transmitting data.
2. **Backend API, Agents, Orchestrator & Playwright Engine (`backend/`)**:
   - Exposes versioned REST + SSE endpoints under `/api/v1`.
   - Enforces payload size caps (`PayloadSizeLimitMiddleware`), browser request origin verification (`RequestOriginMiddleware`), recording origin allowlists (`origin_guard.py`), second-layer sanitization (`sanitizer.py`), and workflow security policies (`policy_validator.py`).
   - Generates workflow drafts via `EchoOrchestrator` coordinating `InterpreterAgent` and `WorkflowBuilderAgent` over `GeminiLLMProvider` (`google-genai`).
   - Executes approved workflows deterministically via `WorkflowExecutor` using Playwright Chromium (`BrowserManager`, `ActionRegistry`, `VariableResolver`, `ElementResolver`, `ResultValidator`).
   - Persists recordings, workflows (with SHA-256 approval hash invalidation), generation runs, executions, comparable snapshots, and run events in local SQLite behind repository abstractions.
3. **Frontend Console (`frontend/`)**:
   - Next.js App Router workspace implementing the **Obsidian Precision** design system (`Overview`, `Recordings`, `Recording Details` with live Generation Canvas, `Workflows`, `Workflow Review & Execution`, `Executions`, `Execution Details`, and `Settings`).
   - Visualizes real agent and Playwright execution events via an n8n-inspired `@xyflow/react` pipeline canvas and node inspector.
4. **Shared Contracts (`shared/schemas/`, `shared/examples/`, `shared/design-tokens.json`)**:
   - All 11 JSON Schemas exported directly from `backend/app/schemas/` using `scripts/generate_schemas.py`.

## API Endpoints (`/api/v1`)

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/health` | Backend health, SQLite status, capability flags, and real counts |
| `POST` | `/api/v1/recordings` | Validate, sanitize, filter, and persist a user-confirmed recording (`201`) |
| `GET` | `/api/v1/recordings` | List stored recording summaries ordered newest-first |
| `GET` | `/api/v1/recordings/{recording_id}` | Retrieve full `RecordingSession` including ordered events & stats |
| `DELETE` | `/api/v1/recordings/{recording_id}` | Permanently delete a recording (`204`) |
| `POST` | `/api/v1/recordings/validate` | Dry-run schema, origin, and sanitization checks without persistence |
| `POST` | `/api/v1/recordings/{recording_id}/generate` | Start Interpreter -> Workflow Builder generation pipeline (`202`) |
| `GET` | `/api/v1/generations/{generation_id}` | Inspect generation run status, tokens, cost estimate, and workflow ID |
| `POST` | `/api/v1/generations/{generation_id}/cancel` | Cancel an active generation run |
| `POST` | `/api/v1/workflows/validate` | Validate a `WorkflowDefinition` JSON object |
| `GET` | `/api/v1/workflows` | List saved workflows |
| `GET` | `/api/v1/workflows/{workflow_id}` | Retrieve full workflow record, validation, and interpretation summary |
| `PATCH` | `/api/v1/workflows/{workflow_id}` | Edit workflow metadata, variables, constants, or steps (invalidates approval) |
| `DELETE` | `/api/v1/workflows/{workflow_id}` | Delete a workflow (`204`) |
| `POST` | `/api/v1/workflows/{workflow_id}/approve` | Approve validated workflow version for execution |
| `POST` | `/api/v1/workflows/{workflow_id}/reject` | Reject workflow draft and clear approval |
| `POST` | `/api/v1/workflows/{workflow_id}/duplicate` | Duplicate a workflow into an unapproved draft (`201`) |
| `POST` | `/api/v1/workflows/{workflow_id}/execute` | Execute an approved workflow via Playwright with typed inputs (`202`) |
| `GET` | `/api/v1/executions` | List execution history (filterable by `workflow_id`) |
| `GET` | `/api/v1/executions/{execution_id}` | Retrieve execution record, step results, extracted outputs, and summary |
| `POST` | `/api/v1/executions/{execution_id}/cancel` | Cancel a queued or running Playwright execution |
| `GET` | `/api/v1/executions/{execution_id}/outputs` | Retrieve validated extracted outputs with provenance |
| `GET` | `/api/v1/executions/{execution_id}/summary` | Retrieve deterministic non-AI `ExecutionSummaryReport` |
| `GET` | `/api/v1/runs/{run_id}/events` | Server-Sent Events (SSE) stream with `after_sequence` replay |
| `GET` | `/api/v1/runs/{run_id}/events/history` | Ordered JSON list of persisted events for `run_id` |

## Phase 3+ Reserved Contracts

Stubs and typed contracts exist for `RecoveryAgent`, `ReporterAgent`, semantic recovery (`backend/app/providers/embeddings/`), `ChangeDetector` (`backend/app/reporting/change_detector.py`), `ScheduleRecordContract` (`backend/app/scheduling/`), and `NotificationRecordContract` (`backend/app/notifications/`). None execute automatically in Phase 2.
