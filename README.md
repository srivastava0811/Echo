# Echo — Show It Once. Automate It Forever.

Echo is an intelligent, agentic browser automation platform that learns workflows by observing users demonstrate tasks once and transforms those demonstrations into reusable, editable, executable, and self-healing automation workflows.

> **Current milestone: Phase 5 — Intelligence Hardening and Echo Demo Lab**
>
> Echo includes browser recording, the existing four AI agents, deterministic workflow compilation, explicit workflow approval, reusable Playwright execution, structured extraction with completeness/type checks, observed-selector repairs, historical comparison, local scheduling, grounded reports and in-app notifications.
>
> Review supports lightweight corrections and reapproval. The optional extension Extract Data mode captures visible field evidence. The local Demo Lab has separate real website mutations and reset controls. Monitoring requires the backend and host to remain running.
>
> Start with the [Demo Guide](docs/DEMO_GUIDE.md), inspect the [measured benchmarks](docs/BENCHMARK_RESULTS.md), and read the [Phase 5 report](docs/PHASE_5_REPORT.md) for validation and remaining limitations. Full Chrome installation and presentation rehearsal remain manual. Optional local embeddings are not required for the demonstration.

---

## Technology Stack

- **Frontend (`frontend/`)**: Next.js 15, React 19, TypeScript, Tailwind CSS, shadcn/ui primitives, React Flow (`@xyflow/react`), Framer Motion, Lucide Icons, Vitest, Testing Library.
- **Backend (`backend/`)**: Python 3.11+, FastAPI, Pydantic v2, Uvicorn, Google GenAI SDK (`google-genai`, configurable primary/fallback models with actual model usage recorded), Playwright (`chromium`), SQLite repositories (`RecordingRepository`, `WorkflowRepository`, `ExecutionRepository`, `SnapshotRepository`, `RecoveryRepository`, `ReportRepository`), Pytest, HTTPX.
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
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

**WSL / Bash:**
```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m playwright install chromium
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

- [Phase 5 Development Report](docs/PHASE_5_REPORT.md)
- [Echo Demo Lab Guide](docs/DEMO_GUIDE.md)
- [Current Demo Readiness and Follow-up Fixes](docs/DEMO_READINESS.md)
- [Measured Benchmark Results](docs/BENCHMARK_RESULTS.md)
- [Persistent Phase 5 Plan](PHASE_5_PLAN.md)

- [Architecture Overview](docs/architecture.md)
- [Agent Architecture (Phase 2)](docs/agent-architecture.md)
- [Browser Execution Engine (Phase 2)](docs/execution-engine.md)
- [Obsidian Precision Design System & Future Canvases](docs/design-system.md)
- [Workflow JSON Schema](docs/workflow-schema.md)
- [Recording System](docs/recording-system.md)
- [Privacy & Security](docs/privacy-and-security.md)
- [Development Plan & Phase Roadmap](docs/development-plan.md)
