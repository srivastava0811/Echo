# Echo Development Plan & Phase Roadmap

## Phase 1 & 1.5: Foundation, Recording Engine & Obsidian Precision UI (Completed)

- Monorepo scaffolding separating `frontend/`, `backend/`, `extension/`, `shared/`, and `demo/`.
- Authoritative Pydantic v2 data contracts and automated JSON Schema export to `shared/schemas/`.
- FastAPI recording ingestion, privacy sanitization, event normalization, and SQLite repository.
- Chrome MV3 recording extension with persistent state, floating overlay, and one-click review submission.
- Obsidian Precision light/dark theme system, Geist typography, and desktop-first workspace shell.
- Controlled `product-catalog` demo website.

## Phase 2: Agentic Intelligence, Browser Execution & Autonomous Workflow Foundation (Current)

- Centralized `BaseLLMProvider` interface with `GeminiLLMProvider` (`google-genai`, `gemini-3.5-flash`) and deterministic `MockLLMProvider` for automated tests.
- `BaseEchoAgent`, `InterpreterAgent`, and `WorkflowBuilderAgent` with structured Pydantic validation and domain guards.
- Deterministic `EchoOrchestrator` + `RunEventManager` (`GET /api/v1/runs/{id}/events` SSE stream with replay).
- Local SQLite persistence for workflows (approval SHA-256 hashing & edit invalidation), generation runs, executions, snapshots, and run events.
- Playwright Chromium execution engine (`BrowserManager`, `ActionRegistry`, `VariableResolver`, `ElementResolver` with ambiguity refusal and typed `RecoveryRequest` contract, `ResultValidator`, `WorkflowExecutor`).
- Deterministic non-AI `ExecutionSummaryReport` and comparable `ResultSnapshot` persistence.
- Frontend React Flow (`@xyflow/react`) Agent Execution Canvas, Node Inspector, Recording "Generate Workflow" pipeline, Workflows review/edit/approve/execute views, and Executions history/detail inspection.
- Demo Scenario D (`announcements.html`, `dataset_v1.json`, `dataset_v2.json`).

## Phase 3: Self-Healing Recovery, AI Reporting & Scheduled Monitoring (Planned — Deferred)

- Three-tier self-healing recovery (`all-MiniLM-L6-v2` semantic embeddings + `RecoveryAgent`).
- `ReporterAgent` AI synthesis grounded strictly in validated outputs and `ChangeSetRecord` comparisons.
- Automated recurring scheduling (`ScheduleRecordContract`), structural change detection (`ChangeDetector`), and user notification delivery (`NotificationRecordContract`).
- Optional Supabase PostgreSQL + Auth migration (`supabase/migrations/`).
