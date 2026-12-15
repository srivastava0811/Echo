# Echo Phase 5 — persistent development plan

Specification: user attachment `e6198e43-eb65-483f-99ac-5b9d81dd60b5/Pasted text.txt`.
Scope: harden the existing four agents, linear executor, local monitoring, and Obsidian Studio. No Phase 6 work.

## Audit and confirmed findings

- Existing recording normalization/sanitizers, trusted permission assembly, input resolver, approval hashes, three recovery tiers, repair store, reports, snapshots, APScheduler, monitor locks, notifications, analytics, canvas, and demo sites are present. Reuse these.
- Confirmed: `RESULTS_UPDATED` accepts unchanged nonempty text; selectorless visibility checks also accept any nonempty body. Trusted assembly downgrades selectorless visibility to that weak assertion.
- Confirmed: extraction fills missing fields with empty strings, accepts empty objects/zero matches, and can replace structured object output with raw text. Only outer types are validated.
- Confirmed: schema validates graph connectivity but not demonstrated chronology or explicit dependencies. No compiler diagnostics.
- Confirmed: step patches retain old entry/next pointers; review UI lacks general step correction. Repository patches assert valid without compiler/security revalidation.
- Existing Tier 2 already lazily loads MiniLM with `local_files_only=True`, falling back to lexical scoring. Embeddings are optional; no startup/live-demo downloads needed.
- Existing monitoring includes authorization hashes and revision invalidation. Snapshot admission and reporter grounding need behavioral regression coverage before changing them.
- Existing demo catalog and announcement datasets are available; README milestone information is stale.
- Hypotheses to test: scheduler races, duplicate record identity, unit/currency comparison, fallback provider budgets, extraction recovery ambiguity. Do not present these as reproduced failures.

## Stages, priorities, and acceptance

| Stage | Priority | Acceptance | Progress |
|---|---|---|---|
| A audit/baseline | P0 | Inventory and baseline suites; reproduce known failures; persist plan | Complete |
| B workflow correctness | P0 | Compiler diagnostics, evidence chronology, explicit dependencies, meaningful outcomes, approval gates | Implemented; regression passed |
| C extraction | P0/P1 | Typed required fields, empty-state evidence, no raw fallback, partial preservation, safe recovery | Implemented; real DOM matrix passed |
| D correction UX | P0 | Name/default/step/selector/field edits, rechain, validate, invalidate approval and monitors | Implemented; typecheck and editor tests passed |
| E Demo Lab | P0 | Actual local mutations/reset, readiness/startup, flagship + backup, repeatable integrated browser test | Implemented; repeated live flagship passed; Chrome presentation rehearsal remains manual |
| F recovery/monitoring | P1 | Bounded semantic caching, safe repairs, baseline/grounding/scheduler regression checks | Implemented and tested; optional embedding comparison unavailable |
| G evidence | P0 | Tests/typechecks/builds, measured benchmarks, repeated demos, visual review, honest limitations | Evidence/report produced; final regression checks recorded below |

## Decisions

- Compiler is deterministic, between trusted synthesis and review, and reruns on edits/approval/execution. Never infer modal/search ordering from action names alone. Use source event sequence and explicit step dependencies.
- Preserve schema version and old field-selector map; add optional bounded typed contracts/evidence. Legacy missing fields must fail safely. Empty collection requires visible container evidence.
- Review warnings are visible; blocking errors prevent approval. Never silently alter approved definitions. Only repair a draft when evidence makes chronology unambiguous; record corrections.
- Preserve approval/security/origin checks. Editing cannot expand origin permissions. Safe baseline admission requires all outputs complete.
- Demonstration controls mutate synthetic website state only, bind loopback, and remain separate from recorded pages. Persisted Echo deletion requires explicit confirmation and demo scoping.
- Live AI/provider and manually installed extension checks must be labeled separately from deterministic/mock integration tests.

## Validation log

- Initial baseline: backend 42 passed; frontend 26 passed (8 files); extension 9 passed (5 files).
- Stage B: 13 new behavioral compiler/normalization tests pass. Existing test expecting weak selectorless outcome downgrade updated to require correction; remaining 41 backend tests passed on first regression run.
- Compiler added to generation events, validation, patches, approval, execution. Complete one-to-one event order supports audited draft correction; uncertain ordering is blocked. Explicit dependencies/preconditions and critical outcomes added.
- Stage C underway: missing/hidden/ambiguous fields, type errors, overflow, duplicates and unverified empty collections fail extraction. Partial records/display values retained. Snapshot admission now rejects any incomplete output.
- Real DOM extraction matrix: 11 controlled conditions, including same-element selector aliases, missing required/optional fields, invalid types/currency, ambiguous repairs, hidden fields, duplicate identities and verified empty state. All passed.
- Extension: explicit visible extraction selection, confirmation/cancel/Escape and underlying-action blocking. 12 tests passed, including 3 new extraction behavior tests.
- Frontend: 26 existing tests and 3 editor tests passed; frontend and extension typechecks passed.
- Live provider evidence: first pair had one compiler-blocked selectorless fill assertion and one full success. Trusted assembly now supplies a fill target/value check from executed action evidence. Subsequent live pair **2/2 passed** (`artifacts/phase5/20261215T032802645483Z_live/results.json`). Actual primary fallback to gemini-3.5-flash-lite observed.
- Initial fixture runs exposed an intentionally failing reporter fixture and artifact-directory collision. Corrected fixture and unique directory generation; no execution results were fabricated. One timing run interrupted across a host execution suspension exceeded its timeout; retained as failed evidence.
- Further confirmed audit gaps fixed: monitor duration/AI/recovery limits were only declared; browser crash bypassed monitor failure finalization; recovery candidate availability was marked validated before post-action checks. Task-scoped budgets and failure finalization now implemented; candidate records remain unverified until outcomes pass.
- Added tests: approval/rechain/origin integrity, explicit monitor limits, browser-crash auto-pause, unsupported report claims, incompatible currencies and scoped reset (7 passed).

## Remaining requirements and limitations

Track incomplete P0/P1/P2 features and external/manual verification here as work proceeds. Do not call Phase 5 or submission ready until repeated real browser monitoring evidence exists. Monitoring requires backend and host to remain running.

### Final evidence and acceptance review

- Final live-model verification: **2/2 passed**, `artifacts/phase5/20261215T035609624657Z_live/results.json`. Both include actual recorder selection, changed-input browser execution, scheduled dispatch, observed repairs, one new record, grounded AI report, notification destination, stored repair reuse and incomplete-baseline rejection.
- Fixture-model integration: **2/2 passed**, `artifacts/phase5/20261215T034159647140Z_fixture/results.json`; real browser/SQLite/scheduler, model fixtures clearly labeled.
- Post-run SQLite verification: each of the four monitors persisted exactly one discovery; unchanged repeat execution persisted zero discovery notifications.
- Extraction benchmark replays the frozen original extractor from `e01b7576106ae2c12dbbc54e29e0e94434bbaf2f`: original 4/11 valid/invalid decisions, 7 invalid acceptances; current 11/11 decisions, 0 invalid acceptances. Typed metadata was a new contract, explicitly distinguished in the report.
- Recovery benchmark: 6 fixed scenarios; original selector 3/6 correct decisions, alternatives 4/6, lexical Tier 2 and full fixture policy 6/6, zero incorrect selections. No weights/thresholds tuned. Optional embeddings unavailable; no improvement claim.
- Production light/dark screenshots inspected for review/editor/results/report/canvas/readiness/notifications; zero page errors. Mobile review width 390/390 after fixing tab overflow. Deterministic extraction repairs do not fabricate AI/human branch activity. Actual findings/accomplishment labels now distinguish reporting from historical discoveries and executed-step counts.
- New snapshot contract `1.1.0` isolates older baselines. Expanded approval hashes return incompatible saved behavior to draft at startup; monitors pause before reconciliation. Documented upgrade/reapproval procedure.
- Additional lifecycle tests cover restart, stale locks, duplicate dispatch and pause/delete during active execution. Typed currency thresholds and incomplete-execution condition suppression tested.
- Handoff documents: `docs/DEMO_GUIDE.md`, `docs/BENCHMARK_RESULTS.md`, `docs/PHASE_5_REPORT.md`; committed compact measurements under `benchmarks/results/`. Generated raw evidence remains under ignored `artifacts/`.

### Deliberate limits / outstanding operational checks

- P1 general semantic/AI-assisted extraction sub-selector synthesis remains deferred; safe observed alternatives and manual correction are implemented. Existing interactive action recovery retains three tiers.
- P1 MiniLM evaluation cannot compare accuracy without the optional model/dependency. Cache-only lazy loading, cache bounds, optional dependency declaration and lexical fallback are implemented.
- P2 larger held-out datasets, multi-hour scheduler soak and additional locale/date formats are deferred.
- Full installed Chrome popup/submission rehearsal and combined PowerShell startup cleanup are manual presentation-machine checks; production capture/selection code and individual actual services were exercised automatically.
- No separate comparison-only or notification-write-only latency measurement and no standalone Pyright run (tool unavailable). Do not imply these checks passed.
- No Phase 6 work.

### Final verification record

- Backend pytest: **73 passed**; frontend Vitest: **29 passed**; extension Vitest: **14 passed**. Raw JUnit/JSON results retained in `artifacts/phase5-tests`.
- Frontend and extension TypeScript checks passed. Both production builds passed. Shared schemas regenerated; Python bytecode compilation passed. PowerShell startup script has no parser errors. Git whitespace check passed (only Windows line-ending notices).
- Final production visual smoke against a copy of the final live database passed, with zero page errors and mobile document width equal to the 390 px viewport. Approved workflows are explicitly switched to Review in the test, matching the product's Run-first behavior for approved definitions.
- Final targeted URL regression rejects missing link attributes rather than fabricating the page URL. Existing schema compatibility is retained; ambiguous entry metadata is a compiler diagnostic, allowing legacy drafts to remain reviewable.
