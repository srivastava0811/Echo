# Echo Architecture (Phase 1)

## Monorepo Separation of Concerns

Echo separates presentation, browser observation, and backend processing into three independent subsystems connected by schema-validated JSON contracts:

1. **Chrome Manifest V3 Extension (`extension/`)**:
   - Captures user-initiated interactions strictly on authorized local demonstration origins (`http://localhost:8080`, `http://127.0.0.1:8080`).
   - Persists recording session state in `chrome.storage.local` so Manifest V3 service worker suspension never drops active state or captured events.
   - Performs first-layer privacy sanitization, selector generation, and user review before transmitting data.
2. **Backend API & Processing Pipeline (`backend/`)**:
   - Exposes versioned REST endpoints under `/api/v1`.
   - Enforces payload size caps (`PayloadSizeLimitMiddleware`), origin allowlists (`origin_guard.py`), and second-layer privacy sanitization (`sanitizer.py`).
   - Normalizes and deduplicates events (`event_normalizer.py`, `event_filter.py`, `event_processor.py`).
   - Persists structured `RecordingSession` records via `RecordingRepository` (`SQLiteRecordingRepository` in Phase 1, designed for future replacement by Supabase/PostgreSQL).
3. **Frontend Console (`frontend/`)**:
   - Next.js App Router dashboard displaying real backend health, recording lists, event timelines, structured JSON inspection, and non-secret runtime settings.
4. **Shared Contracts (`shared/schemas/`, `shared/examples/`, `shared/design-tokens.json`)**:
   - Authoritative JSON Schemas exported directly from `backend/app/schemas/` using `scripts/generate_schemas.py`, plus canonical **Obsidian Precision** design tokens documented in `docs/design-system.md`.

## API Endpoints (`/api/v1`)

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/health` | Backend status, SQLite connectivity, recording count, and non-secret limits |
| `POST` | `/api/v1/recordings` | Validate, sanitize, filter, and persist a user-confirmed recording (`201`) |
| `GET` | `/api/v1/recordings` | List stored recording summaries ordered newest-first |
| `GET` | `/api/v1/recordings/{recording_id}` | Retrieve full `RecordingSession` including ordered events & stats |
| `DELETE` | `/api/v1/recordings/{recording_id}` | Permanently delete a recording (`204`) |
| `POST` | `/api/v1/recordings/validate` | Dry-run schema, origin, and sanitization checks without persistence |
| `POST` | `/api/v1/workflows/validate` | Validate a `WorkflowDefinition` JSON object including cross-field rules |

## Phase 2+ Reserved Packages

Stub packages exist in `backend/app/agents/` (`interpreter/`, `workflow_builder/`, `recovery/`), `backend/app/orchestrator/`, `backend/app/engine/`, and `backend/app/providers/` (`llm/`, `embeddings/`). None execute AI or Playwright logic in Phase 1.
