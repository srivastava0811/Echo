# Echo Development Plan & Phase Roadmap

## Phase 1: Project Foundation and Recording Engine (Current)

- Monorepo scaffolding and separation of `frontend/`, `backend/`, `extension/`, `shared/`, and `demo/`.
- Authoritative Pydantic v2 data contracts and automated JSON Schema export to `shared/schemas/`.
- FastAPI recording ingestion, dry-run validation, workflow schema validation, and SQLite repository.
- Chrome MV3 recording extension with persistent state, floating overlay, privacy sanitizer, and pre-submit review.
- Next.js dark-mode inspection UI (Overview, Recordings, Recording Details, Settings).
- Local `product-catalog` demonstration website with synthetic data.

## Phase 2: AI Workflow Synthesis (Planned — Out of Scope for Phase 1)

- Replaceable Gemini API structured-output provider (`backend/app/providers/llm/`).
- **Interpreter Agent** (`backend/app/agents/interpreter/`): Extracts high-level task intent and parameterizable variables from Phase 1 `RecordingSession` records.
- **Workflow Builder Agent** (`backend/app/agents/workflow_builder/`): Generates schema-valid `WorkflowDefinition` JSON documents.
- Optional Supabase persistence and authentication migration (`supabase/migrations/`).

## Phase 3: Deterministic Execution, Visual Editor & Self-Healing (Planned — Out of Scope for Phase 1)

- Deterministic orchestrator (`backend/app/orchestrator/`) and Playwright Chromium execution engine (`backend/app/engine/`).
- Three-tier self-healing recovery (`all-MiniLM-L6-v2` semantic embeddings + Recovery Agent).
- Interactive React Flow visual workflow editor (`@xyflow/react`) and execution analytics in `frontend/`.
- Selector drift benchmarks in `benchmarks/` targeting `demo/websites/product-catalog/`.
