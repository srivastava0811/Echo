<div align="center">
  <img src="frontend/public/logo.svg" width="64" height="64" alt="Echo logo" />
  <h1>Echo</h1>
  <p><strong>Show It Once. Automate It Forever.</strong></p>
  <p>Teach a browser task by doing it. Turn it into an approved automation that runs, adapts to supported changes, and watches for what matters.</p>
  <p>
    <a href="#see-echo-in-action">See it in action</a> ·
    <a href="docs/DEMO_GUIDE.md">Demo Guide</a> ·
    <a href="#quick-start">Quick Start</a> ·
    <a href="docs/BENCHMARK_RESULTS.md">Benchmark Results</a>
  </p>
</div>

Echo turns browser demonstrations into reusable workflows. Record a task, review the generated plan, approve its scope, and run it with different inputs. For information-gathering tasks, Echo can repeat the workflow locally, compare validated results with earlier runs, and notify you when something changes.

**Teach once → Automate → Adapt → Monitor → Discover.**

A solo working prototype built for the Silicon Valley Buildathon. The core journey is implemented and demonstrated on a controlled Demo Lab and three public listings; support for arbitrary websites is not claimed.

## See Echo in action

<img src="docs/assets/screenshots/execution-trace.png" width="1100" alt="Echo execution trace showing a completed announcement workflow, verified Tier 1 extraction repair, and the monitoring pipeline" />

*Actual application capture: a local announcement workflow completed after a verified extraction-field repair. The trace exposes what ran and which services were skipped. Demo Lab announcement content is synthetic; browser execution and recovery are real.*

### Three public website demonstrations

The following live-model checks used the production recording/extraction code through a test harness, actual API ingestion, workflow compilation and approval, and isolated Chromium replay on **December 15, 2026**. They are individual demonstrations, not general compatibility benchmarks.

| Website | Demonstrated behavior | Observed result | Saved evidence |
|---|---|---|---|
| [Hugging Face](https://huggingface.co/models?sort=created) | Extract recently created repository names and URLs | 30 unique repositories; successful generation and replay | [Live result](docs/assets/evidence/huggingface-live.json) |
| [Hacker News](https://news.ycombinator.com/newest) | Extract stories with stable discussion identities; repeat on a real 30-second schedule | 30 stories per run; unchanged repeat correctly produced no changes | [Live result](docs/assets/evidence/hackernews-live.json) |
| [Yahoo Finance](https://finance.yahoo.com/markets/stocks/most-active/) | Extract typed prices and compare stocks by ticker | 25 stocks; a scheduled repeat found two modified records, including one changed price | [Live result](docs/assets/evidence/yahoo-live.json) |

These scenarios sample the first page. Hugging Face includes community and test repositories; Yahoo supplies the displayed quote timing. New items or price changes are not guaranteed on every check. The author also exercised the installed extension interactively; automated capture does not replace a final installation and recording rehearsal.

<details>
<summary><strong>More genuine application screenshots</strong></summary>

**Review before execution.** Inspect actions, reusable inputs, output contracts and authorized scope.

<img src="docs/assets/screenshots/workflow-review.png" width="1000" alt="Echo workflow review with four ordered actions, a reusable keyword input, recorded output fields and an approved scope" />

**Inspect results and recovery.** A deterministic report cites collected synthetic announcements and the verified repair; this screenshot does not represent an AI-written report.

<img src="docs/assets/screenshots/validated-report.png" width="1000" alt="Echo report displaying source-linked extracted announcements and a verified self-healing repair" />

**Open an individual run's changes.** A real saved Hacker News comparison shows additions and removals against its preceding compatible snapshot.

<img src="docs/assets/screenshots/history-comparison.png" width="1000" alt="Expanded monitor history comparison showing four added and four removed Hacker News stories with their titles and URLs" />

**Discoveries and failures remain visible.** A controlled announcement addition generated a discovery; removing required titles generated a separate failure alert.

<img src="docs/assets/screenshots/notifications.png" width="1000" alt="Echo notification center showing one new-information notification and one missing-required-field failure from the synthetic announcement scenario" />

Screenshots are existing captures from December 14–15 local tests, copied without changing their contents. A submission video and hosted application link are not included; use the [reproducible walkthrough](docs/DEMO_GUIDE.md).

</details>

## The problem—and the product

A researcher checks for new models. A developer refreshes a technical feed. A shopper revisits product prices. A student watches an opportunity board. The browser actions repeat, but recognizing the useful change still takes attention.

Writing a script adds another job: finding selectors, handling inputs, repairing broken targets, and turning collected text into useful results. A site change can interrupt the whole routine.

Echo connects these steps. A demonstration supplies the evidence; AI interprets the task and proposes a declarative workflow; deterministic software validates and executes it. Structured outputs become comparable snapshots. An authorized schedule turns the same workflow into a monitor, with reports and notifications grounded in what actually happened.

## How Echo works

```mermaid
flowchart TD
    Teach["Teach: demonstrate a browser task"] --> Build["Build: interpret and compile a workflow"]
    Build --> Review["Review, correct and approve"]
    Review --> Run["Run approved actions in Chromium"]
    Run --> Target{"Target resolved?"}
    Target -->|Yes| Validate["Validate outcomes and extracted fields"]
    Target -->|No| Recover["Attempt bounded recovery"]
    Recover -->|Verified replacement: retry action| Run
    Recover -->|Unresolved or approval needed| Human["Pause or request human review"]
    Human --> Review
    Validate -->|Complete and valid| Analyze["Analyze results against a compatible snapshot"]
    Validate -->|Uncertain or incomplete| Human
    Analyze --> Notify["Notify when configured conditions match"]
    Analyze --> Monitor["Monitor: explicitly authorize a schedule"]
    Monitor -->|Next scheduled check| Run
```

1. **Teach and build:** record intentional actions and explicitly select collection fields with **Extract Data**. Echo identifies reusable inputs and compiles the proposed sequence.
2. **Review and run:** correct the draft, resolve blocking diagnostics, approve it, and supply inputs. A generated draft is not automatically executable.
3. **Adapt when needed:** supported target failures enter bounded recovery. A candidate must pass eligibility and outcome checks; uncertainty can stop execution or require review.
4. **Monitor and discover:** recurring runs reuse the execution pipeline. Valid results establish a baseline; later comparable runs reveal additions, updates and removals.

## Capabilities that work together

| Purpose | Implemented capability and practical benefit |
|---|---|
| Learn and automate | Browser recording, intent interpretation, parameterized inputs, deterministic compilation and editable review turn one demonstration into a reusable plan. Explicit approval separates generation from execution. |
| Adapt and recover | Multiple target strategies, three-tier interaction recovery, observed extraction alternatives and verified repair reuse handle supported changes without treating a plausible click as success. |
| Extract and understand | Confirmed fields, required/type/identity checks, source URLs, snapshots and grounded reports make collected information inspectable and comparable. |
| Monitor and discover | Local interval, one-time, daily and weekly schedules; field-change and numeric conditions; in-app notifications; history and operational analytics support recurring information checks. |
| Observe and control | The execution canvas, traces, recovery history and authorized scopes explain decisions. History marks changed runs and expands their before-and-after values without making an AI call. |

### What makes Echo different

Echo's contribution is the integrated path from a demonstration to an inspectable, reusable monitor. **AI reasons. Deterministic software acts.**

The comparison below uses a hand-authored, selector-only script as an engineering reference, not as a claim about every automation product.

| Design choice | Hand-authored selector-only script | Echo's implementation |
|---|---|---|
| Creating the automation | Author actions and selectors directly | Demonstrate, generate a declarative draft, then review it |
| Reuse | Add input handling in code | Typed reusable inputs and constrained substitution |
| Broken targets | Implement custom fallbacks | Bounded recovery, ambiguity checks and validated repair records |
| Trusting output | Add result checks manually | Required-field, type, identity and outcome validation before snapshot admission |
| Recurring insight | Assemble scheduling, comparison and alerts | Reuse the approved workflow through the local monitoring pipeline |
| Accountability | Depends on script instrumentation | Approval hashes, provenance, event traces and per-run comparisons |

### Who benefits

| User | Application | Current evidence |
|---|---|---|
| Researchers | Track newly created AI model repositories | Hugging Face listing demonstrated |
| Developers | Watch technical submissions and announcements | Hacker News demonstrated |
| Analysts | Inspect changes in publicly displayed stock information | Yahoo Finance demonstrated; no trading actions |
| Shoppers | Compare catalog results across searches and watch prices | Controlled product catalog verified; retailer integration is prospective |
| Students | Watch public opportunities or hackathon announcements | Potential application; no opportunity-board integration verified |
| Professionals | Repeat browser-based information collection | Core workflow demonstrated; each additional website needs authorization and testing |

## System architecture

The Chrome extension captures the demonstration. The Next.js workspace supports review and inspection. FastAPI's deterministic orchestrator connects AI reasoning, permission checks and isolated browser execution. SQLite stores local state; the scheduler dispatches approved monitoring runs through the same engine.

```mermaid
flowchart TD
    Extension["Chrome extension: capture and review"] --> API["FastAPI control plane and orchestrator"]
    Workspace["Next.js workspace"] <-->|REST and event streams| API
    API --> Generate["Interpreter + Workflow Builder agents"]
    Generate --> Compile["Deterministic compiler and approval gates"]
    Compile --> Engine["Playwright execution engine"]
    API --> Engine
    Engine -->|Supported target failure| Recovery["Recovery Manager: bounded tiers"]
    Recovery -.->|Tier 3 when needed| RecoveryAI["Recovery Agent: bounded proposals"]
    RecoveryAI -.->|Proposal for validation| Recovery
    Recovery -->|Validated retry| Engine
    Engine --> Extract["Structured extraction and outcome validation"]
    Extract --> Compare["Snapshots and deterministic comparison"]
    Compare --> Reports["Reporting service"]
    Reports -.->|Policy permits AI| Reporter["Reporter Agent: grounded summary"]
    Scheduler["APScheduler"] --> Monitor["Monitoring Manager: authorization and limits"]
    Monitor --> Engine
    Compare --> Rules["Monitor conditions and notifications"]
    API <--> DB[("Local SQLite repositories")]
    Compare --> DB
    Monitor --> DB
    Rules --> DB
```

### Four specialized AI agents

| Agent | Invoked for | Responsibility |
|---|---|---|
| Interpreter | Workflow generation | Understand the demonstration, objective and candidate reusable variables |
| Workflow Builder | After interpretation | Propose structured actions and outputs; trusted backend assembly supplies permissions and preserves demonstrated evidence |
| Recovery | Escalation after earlier interaction-recovery tiers are insufficient, within policy budgets | Propose an equivalent observed candidate or recommend review; it does not execute arbitrary code |
| Reporter | Reporting policy or an explicit AI-report request permits it | Summarize validated outputs, sources, changes and recovery evidence |

The compiler, scheduler, comparison engine and notification manager are deterministic services, not additional AI agents. Normal browser execution does not regenerate its workflow on every step. Deterministic reporting is available without a model call; AI-powered generation, Tier 3 recovery and AI reports require a working Gemini configuration.

### Deterministic-first engineering

Schema validation, workflow compilation, origin checks, variable substitution, browser actions, snapshot comparison, numeric calculations, schedule dispatch and notification deduplication stay in conventional software. AI is used where interpretation or reasoning is useful.

This makes the boundary between a proposal and an authorized action explicit. It also makes failures reproducible and lets unchanged monitoring checks use deterministic summaries. Selective model use can avoid unnecessary requests; no measured cost-saving claim is made. Reported costs are estimates, not verified billing.

The trade-offs are deliberate: linear declarative workflows keep plans inspectable but limit complex tasks; explicit extraction contracts require field confirmation but make changes comparable; local scheduling makes the prototype reproducible but requires an awake host. Review and approval add a step in exchange for control over what can run.

### Recovery, with limits

- **Tier 1 — deterministic:** try recorded alternatives and previously verified repairs.
- **Tier 2 — semantic and structural:** rank eligible candidates using lexical, synonym, contextual and structural signals. Optional cached `all-MiniLM-L6-v2` support exists; `sentence-transformers` is not installed in the verified environment, so the measured path used lexical/structural scoring.
- **Tier 3 — AI assisted:** request a bounded candidate proposal when earlier tiers cannot resolve a supported interaction failure.
- **Human oversight:** reject ambiguous or ineligible candidates, enforce attempt/runtime budgets, and request review where required. Repairs become reusable only after independent outcome validation.

Structured extraction currently repairs through explicit observed alternatives or user correction. General semantic or AI-invented extraction-field repair is deferred. Recovery is not a guarantee against arbitrary redesigns.

## Built, tested, broken, improved

| Observed challenge | Engineering decision | Verified outcome |
|---|---|---|
| Generation collapsed repeated modal open/close actions and misplaced them around sorting | Restore recorded occurrences and targets during trusted assembly; reject conflicting provenance/dependencies | A deliberately broken model fixture and live generation replayed both modal pairs in order, with different search inputs |
| Broad standalone “results updated” checks lacked a usable before-state | Attach checks to real actions and use exact fill/select readbacks | Compiler tests reject unsupported standalone checks; generated does not mean validated |
| Missing or ambiguous fields could look like successful collection | Enforce required fields, types, unique identities and explicit empty-state evidence | The controlled extraction matrix rejects all seven invalid cases |
| A candidate match could be mistaken for successful recovery | Validate the actual action outcome before persisting a repair | Controlled live runs reused verified extraction repairs; incomplete results could not replace a valid baseline |
| Monitoring views stayed stale until a manual refresh | Serialize five-second background refreshes, pause during editing and ignore stale responses | Browser checks observed scheduled updates without reloading or overwriting unsaved edits |
| Historical runs could select a newer snapshot as their comparison baseline | Select the preceding comparable snapshot, including deterministic ordering for equal timestamps | Regression tests preserve changed/unchanged markers after later runs exist |
| Real listings use different structures and changing metadata | Add bounded, observed adapters and stable repository/story/ticker identities | Live Hugging Face, Hacker News and Yahoo checks extracted valid structured records; Yahoo observed a real price change |

These are specific engineering fixes, not evidence that every website or failure mode is solved.

## Evidence and benchmarks

### Controlled recovery and extraction

The recovery evaluation covers **six synthetic candidate-decision scenarios**. It does not measure full browser task completion. The full-policy Recovery Agent is a fixture; Tier 2 used lexical/structural scoring, not embeddings.

| Recovery configuration | Correct decisions | Recoverable candidates selected | Unsafe cases safely stopped | Incorrect selections | Model calls |
|---|---:|---:|---:|---:|---:|
| Original selector only | 3/6 | 1/4 | 2/2 | 0 | 0 |
| Deterministic alternatives | 4/6 | 2/4 | 2/2 | 0 | 0 |
| Echo Tier 2 | 6/6 | 4/4 | 2/2 | 0 | 0 |
| Full fixture policy | 6/6 | 4/4 | 2/2 | 0 | 2 fixture calls |

On **11 real Chromium DOM fixtures**, the frozen original extractor made 4/11 correct valid/invalid decisions and accepted seven invalid outputs. The typed extractor made **11/11 correct decisions with zero invalid acceptances**. Typed metadata is a new requirement, so this is a bounded validation comparison rather than a general accuracy or speed improvement.

### End-to-end demonstrations

The two final controlled live-model announcement runs passed **2/2**: generation, review/approval API, original and changed inputs, actual 30-second scheduling, observed-selector repair, comparison, reporting and a correctly linked notification. Each detected exactly one synthetic addition. Subsequent unchanged runs produced **0/2 false record discoveries**; incomplete runs produced no replacement snapshot.

| Controlled live measurement | Run 1 | Run 2 |
|---|---:|---:|
| Workflow generation | 16.585 s | 13.194 s |
| Original-input execution | 1.227 s | 1.257 s |
| Changed-input execution | 0.963 s | 1.044 s |
| Repaired extraction step | 231 ms | 233 ms |
| Report generation | 3.776 s | 2.709 s |
| Website mutation to persisted notification | 34.530 s | 33.542 s |

Notification timing includes waiting for the scheduler and report. Provider quota failures and fallback requests were observed. These small local samples are not service-level guarantees. See the [complete benchmark methods and limitations](docs/BENCHMARK_RESULTS.md), [candidate decisions](benchmarks/results/recovery_phase5.json), [extraction matrix](benchmarks/results/extraction_phase5.json), and [live demonstration summary](benchmarks/results/demo_phase5.json).

Separately, public-site generation/replay took **46.100/3.488 s** for Hugging Face, **10.430/1.626 s** for Hacker News, and **17.151/5.960 s** for Yahoo in the linked individual runs. The scheduled public-site checks used deterministic reporting. These are observed latencies, not an aggregate success rate.

### Automated verification

Rechecked on **December 15, 2026**, on Windows with Python 3.11.9 and Node 26.13.0:

| Check | Result | What it establishes |
|---|---|---|
| Backend pytest | **107 passed** | API, compilation, permissions, recovery/reporting, real DOM extraction, scheduler behavior and historical comparisons |
| Frontend Vitest | **50 passed** | Review/editing, monitoring refresh, change expansion and other workspace behavior using component/service fixtures |
| Extension Vitest | **22 passed** | Recording state, sanitization, selectors and explicit extraction adapters, primarily in jsdom |
| Frontend and extension TypeScript | **Both passed** | Type checking; this is not Python static analysis |
| Frontend production and extension builds | **Passed earlier in the same development session** | Buildability; not rerun for this documentation-only edit |
| Live-model and browser evidence | Controlled 2/2 runs plus the three public-site checks above | Actual browser/API behavior; distinct from mocked unit tests |

No application logic or dependencies were changed for this README. Known non-failing test warnings include FastAPI/HTTPX deprecation, Node webstorage and existing React `act` warnings. A broad held-out website benchmark, extended monitoring soak and comprehensive accessibility audit have not been performed.

## Echo Demo Lab

The Demo Lab makes a changing website reproducible. Its synthetic announcement feed is the flagship scenario; the product catalog is the reusable search/sort/modal backup. A separate control page can publish, modify or remove records, change selectors, introduce ambiguity, remove required fields or change synthetic prices.

Those controls mutate **the website**, not Echo's outputs or reports. Echo must navigate, extract, validate, repair and compare through its real pipeline. Use the lab to show a reliable on-cue change; use the public listings to show access to genuine external data. [Follow the full Demo Guide](docs/DEMO_GUIDE.md).

## Quick Start

### 1. Prerequisites

- Python **3.11+**; verified with **3.11.9**.
- Node.js **26.x** with npm; verified with **26.13.0**. The shipped frontend scripts use `--no-experimental-webstorage`; older Node versions may reject that flag even if they satisfy Next.js's own minimum.
- Git, Chrome with unpacked extensions enabled, and the Playwright Chromium install below.
- A Gemini API key and outbound network access for live workflow generation. Existing approved browser workflows, deterministic comparisons and deterministic summaries do not inherently require an AI call.

### 2. Clone and configure

From a new checkout in PowerShell:

```powershell
git clone https://github.com/srivastava0811/Echo.git
cd Echo
Copy-Item backend/.env.example backend/.env
Copy-Item frontend/.env.example frontend/.env.local
```

Edit `backend/.env` and set `GEMINI_API_KEY` privately. If these files already exist, edit them instead of copying over them. Use the **backend** template: it includes the public execution origins. `GEMINI_MODEL` and `GEMINI_FALLBACK_MODELS` select provider models; configured names do not guarantee quota or availability. Never commit real `.env` files.

### 3. Install dependencies

Run from the repository root:

```powershell
python -m venv backend/.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\backend\.venv\Scripts\python.exe -m playwright install chromium
npm.cmd ci --prefix frontend
npm.cmd ci --prefix extension
npm.cmd run build --prefix extension
```

Use `backend/requirements.txt` for the complete runtime, including Gemini, Playwright and APScheduler. The minimal package metadata alone is not the full application install. Local embeddings are optional and unnecessary for these demos.

### 4. Start the application

The verified Windows helper starts all three services with a dedicated database:

```powershell
.\scripts\Start-EchoDemo.ps1
```

| Service | Local URL |
|---|---|
| Echo workspace | <http://localhost:3100> |
| API documentation | <http://127.0.0.1:8000/docs> |
| API health | <http://127.0.0.1:8000/api/v1/health> |
| Announcement feed | <http://127.0.0.1:8080/announcements.html> |
| Product catalog | <http://127.0.0.1:8080/> |
| Demo Lab controls | <http://127.0.0.1:8080/control.html> |

Data and logs for this helper live in `artifacts/demo-session/`; existing data is preserved. Ctrl+C stops its child services. Occupied ports cause an error. Keep the default ports for the shipped extension and leave the backend/host running for monitoring.

<details>
<summary><strong>Manual Windows startup or Bash/WSL setup</strong></summary>

**Manual PowerShell:** open three terminals from the repository root. Backend:

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Frontend, in terminal two:

```powershell
cd frontend
npm.cmd run dev
```

Demo website, in terminal three:

```powershell
cd demo/websites/product-catalog
node server.mjs
```

**Bash/WSL:** after cloning and entering `Echo`, configure and install:

```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env.local
python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.txt
backend/.venv/bin/python -m playwright install chromium
npm ci --prefix frontend
npm ci --prefix extension
npm run build --prefix extension
```

Set the key in `backend/.env`. Start the same three services in separate Bash terminals, each initially at the repository root:

```bash
cd backend
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```bash
cd frontend
npm run dev
```

```bash
cd demo/websites/product-catalog
node server.mjs
```

Manual startup uses the configured SQLite path, normally `backend/data/echo_recordings.db`, rather than the helper's dedicated database. The PowerShell combined launcher is Windows-specific; Bash commands are the manual alternative, not a claim of a fully rehearsed WSL/Windows-Chrome combination. Chrome and the unpacked extension must be able to reach the local services.

</details>

### 5. Install Echo Recorder

1. Open `chrome://extensions` in Chrome.
2. Enable **Developer mode**, select **Load unpacked**, and choose `extension/dist/`.
3. Pin **Echo Recorder**. Accept the requested site permissions.
4. Reload the extension after rebuilding and refresh the target website tab.

### 6. Make your first automation

1. Open the local [announcement feed](http://127.0.0.1:8080/announcements.html), then click **Start Recording** in Echo Recorder.
2. Enter **Aurora** and click **Apply Filters**.
3. Choose **Extract Data**, select a visible announcement, confirm its fields, then stop and submit the recording.
4. Open the recording in Echo and generate a workflow. Review actions, inputs, fields and compiler diagnostics; correct blocking issues before approval.
5. Approve, run with **Aurora**, then run with **Selector** to verify reusable inputs and different results.
6. Optionally enable a 30-second monitor for Aurora. Establish a baseline, then use the separate lab controls to rename field selectors and publish a synthetic announcement. Inspect the next run's repair, comparison and notification; pause monitoring afterward.

For public-site field names, price conditions and the exact recovery sequence, use the [Demo Guide](docs/DEMO_GUIDE.md).

### Troubleshooting

| Symptom | Check |
|---|---|
| Start Recording is disabled | Use a standard tab on an authorized origin. Reload the rebuilt extension, accept permissions and refresh the tab. |
| Gemini connection, quota or model error | Check key configuration, outbound access and provider availability. Settings readiness marks configured AI as unverified; make an actual generation request before presenting. |
| Workflow generation finishes but validation fails | Inspect compiler diagnostics and correct the draft. Completion is not approval or a successful execution. |
| Monitoring appears idle | Keep the backend and host awake; check the schedule, pause/attention state and last execution. The UI refreshes every five seconds while visible. |
| Old history cannot show a comparison | Required snapshots may have expired; unavailable is distinct from unchanged. |
| Port or browser launch error | Stop the known conflicting local service or install Chromium. The helper does not take over occupied ports. |

## Technology and repository

| Area | Actual implementation |
|---|---|
| Workspace and visualization | Next.js 15, React 19, TypeScript, Tailwind CSS, Radix primitives, React Flow, Recharts, Framer Motion, Lucide and Geist |
| API and contracts | Python, FastAPI, Uvicorn, Pydantic v2 and pydantic-settings |
| AI provider | Google Gemini through `google-genai`; configurable primary/fallback models |
| Browser execution | Playwright Chromium with isolated contexts |
| Recorder | Chrome Manifest V3, TypeScript, Vite, Shadow DOM and Chrome extension APIs |
| Scheduling and persistence | APScheduler 3, IANA time zones through `tzdata`, local SQLite repositories |
| Tests | Pytest, Playwright, HTTPX, Vitest, Testing Library and jsdom |
| Demo infrastructure | Node HTTP server with local HTML/CSS/JS and synthetic datasets |
| Optional recovery dependency | `sentence-transformers` and cached MiniLM; absent in the verified environment |

```text
Echo/
├── frontend/                  # Review, canvas, execution, reports and monitoring
├── extension/                 # Chrome recorder, popup and extraction selection
├── backend/app/               # API, four agents, compiler, engine and services
├── backend/tests/             # Behavioral and real-DOM regressions
├── shared/schemas/            # Exported Pydantic JSON Schemas
├── shared/examples/           # Example recording and workflow contracts
├── demo/websites/product-catalog/ # Demo Lab catalog, feed and mutation server
├── benchmarks/                # Evaluation scripts and committed measurements
├── scripts/                   # Startup, schema export and integration checks
├── docs/                      # Guides, architecture, evidence and screenshots
└── supabase/migrations/        # Future migration reference; not the active store
```

### Developer commands

All PowerShell commands below start at the repository root. Dependencies and Chromium must already be installed. In Bash/WSL, use `backend/.venv/bin/python` in place of the Windows interpreter and `npm` in place of `npm.cmd`.

```powershell
.\backend\.venv\Scripts\python.exe -m pytest backend/tests -q
npm.cmd test --prefix frontend
npm.cmd test --prefix extension
npm.cmd run typecheck --prefix frontend
npm.cmd run typecheck --prefix extension
npm.cmd run build --prefix frontend
npm.cmd run build --prefix extension
.\backend\.venv\Scripts\python.exe scripts/generate_schemas.py
```

Build when the development frontend is stopped: both use its `.next` output. Export shared schemas after changing their Pydantic definitions.

<details>
<summary><strong>Benchmark and end-to-end commands</strong></summary>

Run against isolated test data, with outbound access and valid provider credentials where `--live` is used. These may make paid model calls. Fixture modes mock model responses while retaining real browser/database behavior.

```powershell
.\backend\.venv\Scripts\python.exe benchmarks/run_recovery_benchmark.py --output artifacts/recovery-check.json
.\backend\.venv\Scripts\python.exe benchmarks/run_extraction_benchmark.py --compare-baseline --output artifacts/extraction-check.json
.\backend\.venv\Scripts\python.exe scripts/verify_phase5.py --live --repeats 2
.\backend\.venv\Scripts\python.exe scripts/verify_catalog.py --live
.\backend\.venv\Scripts\python.exe scripts/verify_huggingface.py --live
.\backend\.venv\Scripts\python.exe scripts/verify_hackernews.py --live
.\backend\.venv\Scripts\python.exe scripts/verify_yahoo.py --live
.\backend\.venv\Scripts\python.exe scripts/benchmark_phase2.py
```

`verify_monitor_history.py` is a read-only browser check against a running local app with a retained changed run. `verify_monitoring_refresh.py <catalog-evidence-database>` uses isolated copied evidence and a frontend production build. Full setup and safe lab reset instructions are in the [Demo Guide](docs/DEMO_GUIDE.md). Historical script names do not imply those features are still deferred.

</details>

## Privacy, permissions and limits

Recording is explicitly started and reviewed. The extension excludes sensitive/unrecognized inputs and the backend sanitizes again; this reduces exposure but is not a guarantee that every kind of private information can be recognized. Incognito recording is disabled. Host permissions cover local development, Hugging Face, Hacker News and Yahoo Finance; runtime origin checks further constrain recording and execution.

Approved workflows use strict schemas and backend-assigned permissions. Material changes invalidate approval. Recurring execution needs separate authorization, and recovery is bounded. Execution runs in fresh Chromium contexts rather than importing a user's browser cookies. Arbitrary workflow JavaScript/Python is not supported.

Recordings and operational state are stored locally in Chrome storage/SQLite. **Processing is not entirely on-device:** sanitized recording/context data is sent to Gemini for generation, and relevant execution evidence can be sent for AI recovery/reporting. Keep keys private and record only information you intend to process. See [Privacy and Security](docs/privacy-and-security.md).

### Current boundaries

- This is a functional local prototype, without a hosted service or multi-user authentication deployment.
- Monitoring stops when the backend/host is unavailable. Notifications are in-app; email, Slack and push delivery are not implemented.
- Workflows follow a supported linear structure. General loops, branching, crawling and pagination are not implemented.
- Public adapters cover the demonstrated listings, not arbitrary websites. Consent, verification, login requirements, redesigns and provider quotas can interrupt runs.
- Three-tier interaction recovery is implemented; broad AI-assisted extraction repair and optional embedding evaluation remain incomplete.
- Snapshot retention limits historical comparison. Analytics and cost estimates are operational aids, not certified reliability or billing measurements.

### Future directions

Potential work includes broader website/extraction coverage, loops and conditional workflows, simpler extension distribution, cloud execution, multi-user storage and external notification integrations. These are future directions, not implemented features or delivery commitments.

## Contributions and credits

**Shubh Srivastava** is the solo creator, responsible for the product concept, architecture, development and integration, agentic workflow design, browser/recovery system, UI/UX direction, testing, iteration and demonstration preparation. Development was AI-assisted with **Codex**; this is not a claim that every line was manually written.

Echo builds on Google Gemini/Google GenAI, FastAPI, Pydantic, Playwright, Next.js, React, TypeScript, Tailwind CSS, Radix UI, React Flow, APScheduler, SQLite, Recharts, Framer Motion, Lucide, Geist, Vite, Vitest and the Python/Node ecosystems. The optional MiniLM path uses `sentence-transformers`. Public-site data belongs to its respective sources; use here demonstrates read-only automation and implies no partnership or endorsement. The screenshots and logo use Echo's existing application assets.

No license file is included in this repository; no license grant or open-source status is asserted here.

## Documentation

| Purpose | Reference |
|---|---|
| Setup and complete demonstration | [Demo Guide](docs/DEMO_GUIDE.md) |
| Methods, measurements and limitations | [Benchmark Results](docs/BENCHMARK_RESULTS.md) |
| Component and agent responsibilities | [Architecture](docs/architecture.md) · [Agent Architecture](docs/agent-architecture.md) |
| Browser execution and workflow contract | [Execution Engine](docs/execution-engine.md) · [Workflow Schema](docs/workflow-schema.md) |
| Recording and safeguards | [Recording System](docs/recording-system.md) · [Privacy and Security](docs/privacy-and-security.md) |
| UI foundations and future concepts | [Design System](docs/design-system.md) |
| Inspect the prototype | [GitHub repository](https://github.com/srivastava0811/Echo) · local [API docs](http://127.0.0.1:8000/docs) after startup |
