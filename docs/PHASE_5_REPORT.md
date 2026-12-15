# Echo Phase 5 development report

December 15 interactive follow-up: catalog repeated-action generation and monitoring auto-refresh were fixed and verified after this original evaluation. See [DEMO_READINESS.md](DEMO_READINESS.md) for current behavior, separate live/fixture evidence and presentation-machine rehearsal items. The original measurements below are retained unchanged.

Phase 5's essential vertical slice is implemented and repeatedly demonstrated with real models, real browser recording/execution, persisted snapshots, real scheduled dispatches, observed extraction repair, historical comparison, reports and linked notifications. The four-agent architecture, local execution model, linear workflows and Obsidian Studio remain intact. Phase 6 was not started.

## Initial audit

The repository already contained recording normalization/privacy filters, Interpreter/Builder/Recovery/Reporter agents, trusted assembly, approval hashing, variable substitution, Playwright execution, three recovery tiers, verified-repair persistence, reports, snapshots, APScheduler, monitor locks, conditions, notifications, analytics and canvas components. These were extended rather than rebuilt.

Confirmed issues were:

- Unchanged nonempty body text could pass `results_updated`; selectorless element checks were weakened into this assertion.
- Extraction validated outer container types, accepting missing required fields, broken selectors, empty objects and raw-text substitution for structured objects. Hidden sub-fields were not explicitly rejected.
- Linear graph validation lacked recording chronology and explicit prerequisite checks. Step patches retained stale entry/next pointers and asserted validity without logical compilation.
- Approval hashing omitted root recovery/reporting/monitoring/trigger policies. Incompatible persisted approvals needed a safe upgrade path.
- Recovery candidates were marked successful before independent post-action verification; root recovery policy was not consistently applied.
- Monitor duration, recovery and AI limits were declared but unused. Browser crashes bypassed monitor failure finalization.
- Normalized numeric outputs needed their currency/unit metadata carried into threshold conditions and comparisons. Data conditions also needed to reject incomplete overall executions.
- Review lacked general correction controls. Presentation labels could call all report findings “new” despite a smaller actual historical change count.

A live selectorless fill assertion was reproduced and compiler-blocked. Live logical misordering itself was not reproduced; its prevention/correction was tested with controlled recordings. Optional MiniLM was unavailable. The README's deferred-scheduler milestone was stale.

## Workflow intelligence

`workflow_compiler.py` checks recorded chronology, explicit `depends_on` prerequisites, navigation before page interaction, output producers, output-check ordering, critical outcome coverage, extraction contracts and unsupported selector templates. It uses schema-valid definitions and the existing trusted security layer.

An order correction is permitted only for a complete, unique, one-event-per-step demonstrated sequence. It works on a copy, rebuilds the linear chain and records an informational diagnostic in generation events. Other logical errors remain on an editable draft and block approval. There is no branching engine.

Compiler validation runs during generation, edit validation, approval and execution. Generation now exposes compilation as a deterministic canvas stage. Prompts preserve chronology, selector evidence, variable references and the task objective, and distinguish proposed additions from demonstrated actions. Trusted fill checks use the actual requested value and recorded input target; assertion values are resolved with changed inputs.

Action completion, observed outcome validation and objective completion are separated. Unverifiable recovered actions stop with an uncertain outcome. Missing required outputs and action-only workflows without an independent final objective check cannot be presented as verified success. Structured extraction is independently validated before completion.

## Extraction intelligence

The existing field-selector map is preserved with optional typed field contracts, required/optional status, observed alternatives, collection/empty-state evidence, identity fields, currency and units. Supported field normalization includes text, integer, number, explicit currency, boolean, HTTP(S) URL and ISO date. Original display values and source attribution are retained.

The extractor checks visible unique relative fields, required values, types, identities and size limits. It distinguishes complete, verified empty, partial, missing-container and failed output. Empty collections need both a visible container and an explicit visible empty-state indicator. Structured object extraction never substitutes raw text. Partial output remains inspectable and is rejected from reliable baselines.

The extension adds a bounded Extract Data selection/review/confirmation flow, cancel/Escape, keyboard selection and blocking of underlying page actions. It captures at most 20 visible fields per selected record and bounded structural context, not full DOM trees. Sensitive controls/hidden content are excluded; URL credentials/fragments and sensitive query values are sanitized. Demo controls are outside recorder scope.

Observed selectors come from explicit recording evidence. AI-proposed selectors are not silently marked observed. Editing selectors clears incompatible evidence/alternatives. Review shows expected structure, required fields, types and evidence; actual samples can be shown from an authorized execution in the current session. It never automatically replays consequential actions for a preview.

## Product control and approval integrity

Review now supports name/description editing, existing input/default controls, move-up/down, removal, supported value/URL/selection edits, selector edits, extraction field names/selectors/types/requirements, currency, collection/identity/empty-state configuration and explicit validation. Technical controls remain disclosed separately. Unsaved editor changes disable approval.

Step edits rebuild entry/next pointers, rerun compiler/schema checks, and require reapproval. Security validation checks the original allowed origins before persistence; patches cannot edit the permission policy. Incompatible monitor authorization is paused, including explicit approval revocation.

Approval hashes now cover root execution policies as well as the prior fields. At startup incompatible saved approvals return to draft and dependent monitors pause before scheduling reconciliation. Existing data is preserved. New snapshots use output contract `1.1.0`, isolating pre-hardening baselines until a new compatible run establishes one.

## Recovery improvements

Extraction self-healing uses approved **observed Tier 1 alternatives** inside the visible original container/record. It verifies unique matching elements, complete required fields, expected types and identities. Multiple aliases for the same element are deduplicated; different plausible fields cause safe failure. An unrelated number cannot become a price merely because it parses numerically.

Validated repairs share the existing recovery/repair repositories, keyed by workflow version, extraction step and field identity. They never rewrite approved definitions. Repeated repairs are revalidated and touched as reused; incomplete collection output cannot persist a verified repair.

Existing interactive action recovery retains all three tiers. Candidate availability is now recorded as `candidate_found`; only independent action/outcome checks finalize it as successful. Human-approval-required replacements do not use automatic Tier 1/Tier 2 bypasses. Root/per-step recovery settings and attempt limits are honored.

MiniLM loading was already lazy and cache-only. A bounded embedding cache and bounded scoring inputs were added, alongside a declared optional `semantic` dependency. The evaluated environment used lexical/structural fallback. No embedding benefit or scoring-weight improvement is claimed. General Tier 2/Tier 3 extraction sub-selector invention remains deferred in favor of safe review.

## Monitoring and reporting

Baseline admission rejects incomplete/invalid/unstructured collection results and ambiguous record identities. Comparison separates input sets, workflow versions, snapshot contracts, identities and units/currencies, while retaining ordering/formatting tolerance where supported.

Numeric conditions use normalized field metadata, reject incompatible/unknown requested units and do not evaluate data discoveries from failed/incomplete overall executions. Task-scoped monitor budgets now enforce duration, recovery and provider-attempt limits. Browser failures finalize monitor counters/notifications and can trigger auto-pause.

Behavioral lifecycle tests cover actual lifespan restart/schedule restoration, stale-lock cleanup, duplicate scheduled dispatch, pause/delete during execution and browser-crash auto-pause. Existing concurrency, frequency limits and recurring authorization remain in place.

Reporter input now includes deterministic counts, duration, recovery totals and historical changes. Grounding rejects unsupported numeric claims, missing output/source support, unrelated source attribution, incompatible historical claims and unsupported recovery claims. Failure falls back to a deterministic report while preserving browser results. This is stronger evidence checking, not a proof of every natural-language paraphrase.

The Gemini provider uses native asynchronous requests with cancellation, a shared invocation time budget, bounded total attempts and cleanup. Nested agent retries no longer restart exhausted provider fallback chains; domain correction remains bounded. Successful response usage is accumulated, and actual attempted models/failure statuses are recorded. Cost remains an explicit reference-rate estimate, not verified billing.

## Demo Lab

The existing synthetic newsroom/catalog now has a separate local control panel with reset, ID/label/position/structure changes, extraction selector changes, publish/modify/remove, price changes, ambiguity and missing-information scenarios. Controls mutate the actual website/dataset. The server binds loopback and protects mutation requests with local Host, same-origin and explicit JSON/header checks.

Settings includes an actual readiness probe. AI configuration is distinguished from verified connectivity, and optional missing embeddings do not prevent startup. The startup script uses an isolated marked demo database; reset requires explicit confirmation and cannot address ordinary backend data. Startup syntax and individual service startup were checked; rehearse the combined PowerShell session shutdown on the presentation machine.

Use [DEMO_GUIDE.md](DEMO_GUIDE.md) for setup, exact flagship/backup sequences, timing, controls, reset, troubleshooting and optional model preparation.

## Demonstration verification

The final live pair passed **2/2**, using a real browser recording bridge to the production capture/selection code, actual provider generation and reporting, production API approval, changed-input Chromium execution, snapshots, two genuine 30-second APScheduler dispatches, real DOM/data mutation, validated extraction recovery, one detected addition, report generation and a notification linking to the correct execution. Each also revalidated stored repair reuse and rejected a later missing-required-field extraction from the baseline.

A post-run SQLite check confirmed exactly one discovery notification per live monitor and zero discovery notifications for its unchanged repeat execution. Two fixture-model integrations also passed 2/2 with real browser/database/scheduler behavior. Mock generation is explicitly labeled.

Earlier compiler, fixture, artifact-collision and host-suspension failures are recorded in the benchmark report rather than hidden. Loading and authorizing the complete extension through the presenter's Chrome popup is still a manual rehearsal; the automated bridge does not claim to test that installation flow.

## Benchmark results

See [BENCHMARK_RESULTS.md](BENCHMARK_RESULTS.md) and the committed [measurement JSON](../benchmarks/results/demo_phase5.json).

- Six candidate scenarios: selector-only 3/6 correct decisions; deterministic alternatives 4/6; Tier 2 6/6; full fixture policy 6/6. Both unsafe cases stopped; no incorrect candidate selection. This measures candidate decisions, not browser task completion.
- Eleven real-DOM extraction conditions: original frozen extractor 4/11 valid/invalid decisions with seven invalid acceptances; Phase 5 11/11 with zero invalid acceptances. The comparison explicitly notes that typed metadata was a new requirement.
- Final live generation: 16.585 s and 13.194 s. Original/changed-input browser execution: 0.963–1.257 s. Repaired extraction steps: 231/233 ms. Reports: 3.776/2.709 s. Mutation-to-notification: 34.530/33.542 s including the actual scheduler wait.
- Actual primary HTTP 429 failures and fallback use were observed. Both final reporters used `gemini-3.5-flash-lite`. Small local samples do not establish general success rates or availability guarantees.

## Visual verification

Production browser capture covered Review, expanded editor, extraction structure, actual results, report, canvas, notifications, readiness and local mutation controls. Light/dark screenshots were inspected. The 390 px mobile review has no horizontal document overflow after the tab-layout fix. The canvas no longer shows dormant AI/human recovery nodes for a deterministic extraction repair. Report findings/accomplishment labels no longer imply every item is a new historical discovery or a one-to-one executed step.

The browser smoke check recorded zero page errors. Reduced-motion mode was enabled. Native controls and labeled move/remove buttons support keyboard use; extraction selection supports Tab/Enter and Escape with temporary focus state restored. This is a targeted visual/accessibility review, not a comprehensive assistive-technology audit.

## Tests and builds

The final validation evidence is linked in [BENCHMARK_RESULTS.md](BENCHMARK_RESULTS.md) and the persistent [plan](../PHASE_5_PLAN.md). It includes backend behavioral tests, frontend/extension Vitest, both TypeScript checks, frontend production build, extension build, regenerated shared schemas and Python bytecode compilation. A standalone Python static type checker was not installed, so no Pyright-clean claim is made.

| Check | Actual result |
|---|---|
| Backend pytest | 73 passed |
| Frontend Vitest | 29 passed, 0 failed |
| Extension Vitest | 14 passed, 0 failed |
| Frontend / extension TypeScript | Both passed |
| Frontend production build | Passed |
| Extension production build | Passed |
| Python compilation / shared schema generation | Passed |
| PowerShell startup parser | No parse errors |
| Production visual smoke | Passed; 0 page errors; 390/390 px mobile width |
| Final live flagship | 2/2 passed |

Known non-failing environment/test warnings include FastAPI/HTTPX deprecation, Node experimental webstorage and existing React test `act` warnings. No dependency migration was introduced to suppress them.

## Remaining limitations

- General AI-assisted/semantic extraction field repair is deferred; observed alternatives or user correction are required. No crawler, pagination engine or arbitrary code editor was added.
- Optional MiniLM accuracy comparison was unavailable; lexical fallback was measured and retained.
- Full Chrome popup/install/submission rehearsal and combined startup-script cleanup remain manual on the presentation machine.
- The product catalog remains the backup and has existing real parameterized execution regression coverage; the repeated live scheduled flagship is the announcement scenario.
- No broad held-out workflow dataset, multi-hour monitoring soak, broad browser accessibility audit, or separately instrumented comparison/notification-write latency was performed.
- Compiler guarantees are bounded by recording evidence and explicit contracts. It cannot infer arbitrary website semantics or establish a meaningful outcome without evidence.
- Monitoring requires the backend and host to remain running. Provider quota and network failures can still require fallback or review.

## Submission readiness

The controlled flagship is backed by repeated real live-model verification and reproducible commands. Before recording the final submission, load/reload the built extension in Chrome, run one manual recording/submission on the presentation machine, verify that the intended services occupy the default ports and use the isolated demo database, check current provider quota, and rehearse the exact control sequence and shutdown/reset. Keep the product catalog backup ready and disclose any deterministic reporter fallback. These remaining operational checks should not be represented as already completed.
