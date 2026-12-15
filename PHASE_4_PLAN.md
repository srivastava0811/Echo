# Echo — Phase 4 Development Plan
## Autonomous Monitoring, Scheduling, Notifications, and Analytics

## 1. Repository Audit Findings

- **Backend**: FastAPI (`backend/app/main.py`) with lifespan-initialized SQLite repositories (`SQLiteRecordingRepository`, `SQLiteWorkflowRepository`, `SQLiteGenerationRepository`, `SQLiteExecutionRepository`, `SQLiteSnapshotRepository`, `SQLiteRunEventRepository`, `SQLiteRecoveryRepository`, `SQLiteReportRepository`). Execution runs via `EchoOrchestrator.start_execution()` -> Playwright Chromium engine + `RecoveryManager` (3-tier) + `ReportingService` (`ReporterAgent` + `snapshot_comparator`). Note: `TriggerType` already supports `manual`, `recurring_interval`, `daily_time`, `one_time_scheduled`, and `event_triggered`.
- **Frontend**: Next.js 15 + React 19 + TypeScript + Tailwind CSS + Radix primitives (`dialog`, `tabs`, `slot`) + React Flow (`@xyflow/react`) + Lucide icons under the Obsidian Studio design system. Sidebar (`sidebar.tsx`) currently has Overview, Recordings, Workflows, Executions, Settings.
- **Gap**: APScheduler (`apscheduler`), IANA `tzdata`, and `recharts` are not yet installed. `backend/app/scheduling/`, `monitoring/`, `notifications/`, and `analytics/` need full deterministic implementations wired cleanly to the existing orchestrator and SQLite database.

## 2. Implementation Stages & Requirements Mapping

| Stage | Scope | Key Modules |
|---|---|---|
| **Prep** | Plan doc & dependencies | `PHASE_4_PLAN.md`, `apscheduler>=3.10.4,<4.0.0`, `tzdata>=2024.1`, `recharts` |
| **Stage A** | Scheduling foundation, schemas, timezones, persistent jobs, restart recovery | `schemas/schedule.py`, `schemas/monitor.py`, `schemas/notification.py`, `schemas/analytics.py`, `scheduling/schedule_validator.py`, `scheduling/scheduler.py`, `database/phase4_repository.py` |
| **Stage B** | Monitoring Manager, recurring auth, locks, rate limits, failure auto-pause, condition evaluation, orchestrator integration | `monitoring/condition_evaluator.py`, `monitoring/monitor_manager.py`, `orchestrator/orchestrator.py`, `api/routes/workflows.py` |
| **Stage C** | Deterministic notifications, deduplication, analytics SQLite aggregations, API routes, lifespan wiring | `notifications/notification_manager.py`, `analytics/analytics_service.py`, `api/routes/{monitors,notifications,analytics}.py`, `main.py` |
| **Stage D** | Navigation, Header NotificationBell, Notification Center, Monitor Configuration & Conditions Builder, Dashboard, Monitor Details, Overview integration | `components/notifications/`, `components/monitoring/`, `app/{monitoring,notifications}/`, `layout/{sidebar,header}.tsx` |
| **Stage E** | Scheduled Execution Canvas nodes, simplified & detailed monitoring pipelines, Phase 4 SSE events | `types/events.ts`, `services/run-events-client.ts`, `components/canvas/agent-execution-canvas.tsx` |
| **Stage F** | Analytics Dashboard with date/entity filters and theme-aware Recharts charts | `components/analytics/analytics-dashboard.tsx`, `app/analytics/page.tsx` |
| **Stage G** | Unit & integration tests (backend pytest + frontend Vitest), live daemon restart, HTTP verification | `backend/tests/test_phase4_monitoring_and_analytics.py`, `frontend/tests/phase4-monitoring-notifications-analytics.test.tsx` |

## 3. Architectural Decisions & Limitations

- Reuse **existing 4 AI agents only** (`InterpreterAgent`, `WorkflowBuilderAgent`, `RecoveryAgent`, `ReporterAgent`). Scheduling, condition evaluation, notifications, and analytics are 100% deterministic.
- Reuse **existing Playwright execution engine & `EchoOrchestrator`** (`trigger_type`, `trigger_id` on `ExecutionRecord`), adding monitor-level SQLite locks (`monitor_locks` with startup stale-lock release) and unique dispatch keys (`monitor_dispatches`).
- **Authorized Demo Intervals**: `30s` and `60s` interval presets are strictly restricted to workflows whose origins are all listed in `allowed_demo_origins` (localhost demonstration environment). External workflows enforce `>= 15 minutes`.
- **Host Availability**: Local APScheduler monitoring requires the Echo backend and host machine to remain running; missed runs coalesce rather than bursting on restart.
- **Test Configuration**: `Settings.enable_scheduler` allows test suites to run cleanly or test scheduler hooks explicitly without background threads interfering.

## 4. Progress Tracker

- [x] Repository audit & plan creation
- [x] Stage A — Scheduling Foundation
- [x] Stage B — Monitoring Engine & Orchestrator Integration
- [x] Stage C — Notifications, Analytics & APIs
- [x] Stage D — Monitoring & Notification UI
- [x] Stage E — Agent Canvas Integration
- [x] Stage F — Analytics Dashboard
- [x] Stage G — Full Test Suite & Verification
