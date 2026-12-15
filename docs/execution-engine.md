# Echo Browser Execution Engine

Approved workflows execute deterministically using Python Playwright (`chromium`) without invoking AI workflow-generation agents.

## Pipeline Stages

1. **Approval Verification (`WorkflowRepository`)**: Only workflows in `approved` state whose SHA-256 `approval_hash` matches the current execution definition can run. Any edit affecting steps, inputs, outputs, permissions, or settings invalidates prior approval.
2. **Variable Resolution (`VariableResolver`)**: Validates supplied input values and defaults against typed variable schemas (`string`, `integer`, `number`, `boolean`, `enum`) and enforces bounds (`min_length`, `max_length`, `min_value`, `max_value`, `pattern`). Substitutes `{{inputs.<id>}}` deterministically without `eval` or arbitrary expressions.
3. **Isolated Browser Session (`BrowserManager`)**:
   - Launches Chromium (`headed` default for manual runs; `headless` supported).
   - Opens an isolated context (`accept_downloads=False`, popups auto-closed, no imported user browser profiles/cookies).
   - Intercepts `document` requests via Playwright routing to abort navigation/redirects outside `allowed_execution_origins`.
4. **Deterministic Element Resolution (`ElementResolver`)**:
   - Strategy priority: `test_id` -> `role` + `accessible_name` -> `label` -> `placeholder` -> `text` -> `css`.
   - Enforces unique resolution (`count == 1`), visibility, and enabled state.
   - Refuses to guess on ambiguous matches (`count > 1`) and generates a typed `RecoveryRequest` on `element_not_found`, `ambiguous_selector`, or `element_disabled`.
5. **Action Registry (`ActionRegistry`)**: Supports `navigate`, `click`, `fill`, `select`, `check`, `uncheck`, `radio`, `submit`, `scroll`, `wait`, `extract`, `set_variable`, and `validate`. Arbitrary JS/Python execution is prohibited.
6. **Outcome Validation (`ResultValidator`)**: Evaluates `ValidationCondition` assertions (`url_contains`, `url_equals`, `element_visible`, `element_hidden`, `element_text_contains`, `element_value_equals`, `results_updated`, `result_count_at_least`, `output_present`) distinguishing `outcome_validated` from `outcome_uncertain`.
7. **Snapshots & Deterministic Summary (`app/reporting/`)**:
   - `maybe_create_snapshot`: Persists comparable `ResultSnapshot` records keyed by `(workflow_id, workflow_version, input_fingerprint)` only after validated completion.
   - `build_execution_summary`: Builds factual non-AI `ExecutionSummaryReport` strictly from observed step outcomes, extracted item counts, errors, and visited URLs.

## Recovery and Structured Outputs

Supported interaction failures can enter `RecoveryManager`: recorded/verified alternatives, lexical/structural candidate scoring, then policy-bounded Recovery Agent proposals. Eligibility, ambiguity and independent outcome checks apply before a repair is persisted. Optional cached MiniLM embeddings are supported but were absent in the verified environment. Human decisions are available through the recovery API; uncertainty is not treated as success.

Extraction enforces required/type/identity/completeness contracts and carries source provenance. Field repair uses observed alternatives or manual correction; general AI-invented extraction selectors are deferred. Incomplete or invalid extraction cannot establish a replacement snapshot.

## Recurring Runs and Reporting

The local Monitoring Manager dispatches authorized scheduled executions through the same engine. Snapshot comparison selects the preceding compatible baseline, including deterministic ordering for equal timestamps. Monitor conditions and notification deduplication are deterministic. Reporting can use a deterministic summary or a policy-controlled grounded Reporter Agent call. The backend/host must remain available; notifications are in-app.
