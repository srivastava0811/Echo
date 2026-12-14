# Echo — Show It Once. Automate It Forever.

Echo is an intelligent, agentic browser automation platform that learns workflows by observing users demonstrate tasks once and transforms those demonstrations into reusable, editable, executable, and self-healing automation workflows.

> **Current Milestone:** **Phase 3 — Intelligent Self-Healing, Agentic Reporting & Obsidian Studio Results Experience**
>
> Echo now includes a complete end-to-end vertical slice across browser recording, multi-agent workflow synthesis, Playwright execution, three-tier self-healing recovery, historical comparison, and grounded AI reporting:
> - **Phase 1 & 1.5 (Foundation & Obsidian Precision)**: Modular monorepo, Chrome Manifest V3 extension with floating Shadow DOM controls, privacy sanitization, authoritative Pydantic v2 + shared JSON schemas, and Obsidian Precision dark/light design tokens.
> - **Phase 2 & 2.5 (Agentic Intelligence, Execution & Obsidian Studio UX)**: Centralized Gemini LLM provider with automatic fallback models (`gemini-3.5-flash` -> `gemini-3.5-flash-lite` -> `gemini-3.1-flash-lite`), `InterpreterAgent` and `WorkflowBuilderAgent`, deterministic orchestrator with real-time SSE streaming, approval-gated workflows, Playwright Chromium execution with typed inputs and extraction provenance, **Teach -> Build -> Review -> Run -> Results** studio journey, and a left-to-right React Flow Agent Execution Canvas (`Simplified`, `Detailed Trace`, and `List` views).
> - **Phase 3 (Self-Healing, Reporting & Results)**: Three-tier recovery (`RecoveryManager`: Tier 1 Deterministic alternative/verified locators, Tier 2 Semantic/Lexical candidate scoring, Tier 3 `RecoveryAgent` + human approval dialog), historical snapshot comparison (`snapshot_comparator.py`), grounded `ReporterAgent` with deterministic fallback summaries, adaptive Results & Report UI (`ReportView`, `ResultRenderer`, `ComparisonResultPanel`, at-a-glance highlights, and post-run completion modal), and a synthetic recovery benchmark (`benchmarks/run_recovery_benchmark.py`).
> - **Deferred to Future Phases**: Recurring scheduling (`APScheduler`), outbound notification channels, and optional Supabase PostgreSQL/Auth migration.

---

## Technology Stack

- **Frontend (`frontend/`)**: Next.js 15, React 19, TypeScript, Tailwind CSS, shadcn/ui primitives, React Flow (`@xyflow/react`), Framer Motion, Lucide Icons, Vitest, Testing Library.
- **Backend (`backend/`)**: Python 3.11+, FastAPI, Pydantic v2, Uvicorn, Google GenAI SDK (`google-genai`, `gemini-3.5-flash` with `gemini-3.5-flash-lite` / `gemini-3.1-flash-lite` fallbacks), Playwright (`chromium`), SQLite repositories (`RecordingRepository`, `WorkflowRepository`, `ExecutionRepository`, `SnapshotRepository`, `RecoveryRepository`, `ReportRepository`), Pytest, HTTPX.
- **Browser Extension (`extension/`)**: Chrome Manifest V3, TypeScript, Vite, Chrome Extension APIs (`storage`, `activeTab`, `tabs`), Shadow DOM overlay, Vitest.
- **Demo Website (`demo/websites/product-catalog/`)**: Zero-dependency HTML/CSS/JS + Node HTTP server with synthetic product catalog and Scenario D AI announcements datasets (`dataset_v1.json`, `dataset_v2.json`).
- **Benchmarks (`benchmarks/`)**: Automated three-tier recovery evaluation (`run_recovery_benchmark.py`).

---

## Directory Structure

```text
echo/
├── frontend/                  # Next.js Obsidian Studio UI (Overview, Recordings, Workflows, Executions, Results & Reports)
├── backend/                   # FastAPI API, Agents (Interpreter, WorkflowBuilder, Recovery, Reporter), 3-tier Recovery, Playwright engine & SQLite
├── extension/                 # Chrome MV3 extension (background worker, content script, overlay, popup)
├── shared/
│   ├── schemas/               # Auto-generated JSON Schemas from backend Pydantic models
│   └── examples/              # Authoritative example workflow & recording payloads
├── demo/websites/
│   └── product-catalog/       # Controlled local demonstration website & announcements datasets
├── supabase/migrations/       # Planned PostgreSQL migration reference
├── benchmarks/                # Phase 2 & Phase 3 recovery benchmark scripts
├── docs/                      # Architecture, schema, recording, privacy, and roadmap docs
└── scripts/                   # Schema generation (generate_schemas.py) & E2E benchmarks
```

---

## Quick Start

### 1. Environment Configuration

Copy `.env.example` files as needed (defaults work out-of-the-box for localhost development):

- Root template: `.env.example`
- Backend: `backend/.env.example` -> `backend/.env`
- Frontend: `frontend/.env.example` -> `frontend/.env.local`

### 2. Backend Startup (FastAPI on `127.0.0.1:8000`)

**Windows PowerShell:**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

**WSL / Bash:**
```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

OpenAPI docs are available locally at `http://127.0.0.1:8000/docs`.

### 3. Demonstration Website Startup (`http://localhost:8080`)

**Windows PowerShell / WSL:**
```bash
cd demo/websites/product-catalog
node server.mjs
```

### 4. Build & Install the Chrome Extension

**Windows PowerShell:**
```powershell
cd extension
npm.cmd install
npm.cmd run build
```

**WSL / Bash:**
```bash
cd extension
npm install
npm run build
```

To install in Google Chrome:
1. Open `chrome://extensions`.
2. Enable **Developer mode** (top right).
3. Click **Load unpacked** and select `extension/dist/`.
4. Pin **Echo Recorder** in your Chrome toolbar.

### 5. Frontend Startup (`http://localhost:3100`)

**Windows PowerShell:**
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

**WSL / Bash:**
```bash
cd frontend
npm install
npm run dev
```

*(Note: On Node.js v25/v26+, `frontend/package.json` scripts invoke Next.js with `node --no-experimental-webstorage` to prevent experimental server-side `localStorage` warnings/errors during SSR.)*

---

## Regenerating Shared JSON Schemas

Whenever Pydantic models in `backend/app/schemas/` change:

**Windows PowerShell:**
```powershell
.\backend\.venv\Scripts\python.exe scripts\generate_schemas.py
```

**WSL / Bash:**
```bash
backend/.venv/bin/python scripts/generate_schemas.py
```

---

## Running Automated Tests

- **Backend (FastAPI + Playwright Chromium setup):**
  ```powershell
  cd backend
  .\.venv\Scripts\python.exe -m pip install -r requirements.txt
  .\.venv\Scripts\python.exe -m playwright install chromium
  ```
- **Backend (Pytest):**
  ```powershell
  cd backend; .\.venv\Scripts\python.exe -m pytest -q
  ```
- **Extension (Typecheck + Vitest):**
  ```powershell
  cd extension; npm.cmd run typecheck; npm.cmd test
  ```
- **Frontend (Typecheck + Vitest + Build):**
  ```powershell
  cd frontend; npm.cmd run typecheck; npm.cmd test; npm.cmd run build
  ```
- **Real Gemini + Playwright E2E Benchmark:**
  ```powershell
  .\backend\.venv\Scripts\python.exe scripts\benchmark_phase2.py
  ```
- **Phase 3 Three-Tier Recovery Benchmark:**
  ```powershell
  .\backend\.venv\Scripts\python.exe benchmarks\run_recovery_benchmark.py
  ```

---

## Documentation Index

- [Architecture Overview](docs/architecture.md)
- [Agent Architecture (Phase 2)](docs/agent-architecture.md)
- [Browser Execution Engine (Phase 2)](docs/execution-engine.md)
- [Obsidian Precision Design System & Future Canvases](docs/design-system.md)
- [Workflow JSON Schema](docs/workflow-schema.md)
- [Recording System](docs/recording-system.md)
- [Privacy & Security](docs/privacy-and-security.md)
- [Development Plan & Phase Roadmap](docs/development-plan.md)
