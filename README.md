# Echo — Show It Once. Automate It Forever.

Echo is an intelligent, agentic browser automation platform that learns workflows by observing users demonstrate tasks once and transforms those demonstrations into reusable, editable, executable, and self-healing automation workflows.

> **Current Milestone:** **Phase 1 — Project Foundation and Recording Engine**
>
> Phase 1 establishes the monorepo architecture, authoritative Pydantic v2 schemas, shared JSON Schemas, FastAPI recording ingestion & validation API, local SQLite persistence, Chrome Manifest V3 recording extension, Next.js inspection console, and a controlled local demonstration website. AI agents, Playwright execution, and self-healing recovery are explicitly deferred to Phases 2–3.

---

## Technology Stack

- **Frontend (`frontend/`)**: Next.js 15, React 19, TypeScript, Tailwind CSS, shadcn/ui primitives, Framer Motion, Lucide Icons, Vitest, Testing Library (`@xyflow/react` installed and reserved for Phase 3).
- **Backend (`backend/`)**: Python 3.11+, FastAPI, Pydantic v2, Uvicorn, SQLite (`RecordingRepository` interface), Pytest, HTTPX.
- **Browser Extension (`extension/`)**: Chrome Manifest V3, TypeScript, Vite, Chrome Extension APIs (`storage`, `activeTab`, `tabs`), Shadow DOM overlay, Vitest.
- **Demo Website (`demo/websites/product-catalog/`)**: Zero-dependency HTML/CSS/JS + Node HTTP server with synthetic product data.
- **Future Phases (Deferred)**: Gemini API, `all-MiniLM-L6-v2` embeddings, Playwright, Supabase/PostgreSQL.

---

## Directory Structure

```text
echo/
├── frontend/                  # Next.js inspection UI (Overview, Recordings, Details, Settings)
├── backend/                   # FastAPI API, Pydantic schemas, sanitization & SQLite repository
├── extension/                 # Chrome MV3 extension (background worker, content script, overlay, popup)
├── shared/
│   ├── schemas/               # Auto-generated JSON Schemas from backend Pydantic models
│   └── examples/              # Authoritative example workflow & recording payloads
├── demo/websites/
│   └── product-catalog/       # Controlled local demonstration website
├── supabase/migrations/       # Planned Phase 2 PostgreSQL migration reference (inactive in Phase 1)
├── benchmarks/                # Reserved for Phase 3+ self-healing benchmarks
├── docs/                      # Architecture, schema, recording, privacy, and roadmap docs
└── scripts/                   # Schema generation script (generate_schemas.py)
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

- **Backend (Pytest):**
  ```powershell
  cd backend; .\.venv\Scripts\pytest.exe -v
  ```
- **Extension (Typecheck + Vitest):**
  ```powershell
  cd extension; npm.cmd run typecheck; npm.cmd test
  ```
- **Frontend (Typecheck + Vitest + Build):**
  ```powershell
  cd frontend; npm.cmd run typecheck; npm.cmd test; npm.cmd run build
  ```

---

## Documentation Index

- [Architecture Overview](docs/architecture.md)
- [Obsidian Precision Design System & Future Canvases](docs/design-system.md)
- [Workflow JSON Schema](docs/workflow-schema.md)
- [Recording System](docs/recording-system.md)
- [Privacy & Security](docs/privacy-and-security.md)
- [Development Plan & Phase Roadmap](docs/development-plan.md)
