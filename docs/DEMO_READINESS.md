# Demonstration readiness and next fixes

Checkpoint: December 15, 2026 (America/New_York). This supplements the measured Phase 5 report with issues found during interactive testing.

## Current status

- The frontend runs at `http://localhost:3100`, API documentation at `http://127.0.0.1:8000/docs`, and the Demo Lab at `http://127.0.0.1:8080/`.
- The dedicated session preserves recordings and workflows in `artifacts/demo-session/echo.db`. Runtime data, API keys, browser artifacts and logs are excluded from Git.
- Workflow generation initially failed with `ConnectError` because the servers inherited the agent's network sandbox. Restarting the same session with authorized network access restored actual Gemini requests and generated a saved draft from the original recording. A configured API key alone does not establish connectivity.
- The repeated automated announcement scenario passed two final live-model runs. This does not establish that every generated catalog draft is valid.

## Interactive issues and follow-up fixes

| Priority | Issue | Fix and verification |
|---|---|---|
| P0 | Repeated catalog interactions lost chronology during generation | Trusted assembly restores each recorded control action and exact target occurrence, retaining both modal pairs in order. Unknown provenance and conflicting dependencies still block. A deliberately broken model fixture and a live Gemini generation both replayed Laptop and Pro successfully in real Chromium. |
| P1 | Monitoring pages showed stale data | Visible dashboard/detail pages refresh every five seconds, serialize requests, reject stale responses and retain loaded data on refresh failures. Polling pauses during editing and hidden tabs. A production-browser check observed two real scheduled catalog runs updating history/findings without reloading, with zero page errors. |
| P1 | Broad standalone result validation | New generation attaches content-change checks to the actual action and uses precise fill/select readbacks. Unusable standalone checks are compiler errors. Both role selector formats emitted by the recorder are now supported by execution and validation. |

These are product issues. Asking the user to avoid ordinary repeated clicks is a temporary reproduction simplification, not a general solution.

## Demonstration sequence

Use [DEMO_GUIDE.md](DEMO_GUIDE.md) for full operating instructions. Rehearse with the installed extension and the host awake.

1. Check readiness and make one actual generation request before presenting.
2. Reset only the synthetic website through the separate controls tab; preserve Echo's database.
3. Record one goal: search for Aurora, apply filters, explicitly confirm announcement extraction, then stop and submit.
4. Show the generated draft and validation status. Review inputs, actions and output fields, then explicitly approve.
5. Run with Aurora, inspect structured outputs, then run with Selector to demonstrate reuse.
6. Authorize a local demo schedule, establish a compatible baseline and show history.
7. Rename field selectors and publish a synthetic announcement through website controls. Wait for the real scheduled run and reporting.
8. Show the verified repair, added record, comparison, report and notification destination. An unchanged repeat must not create another discovery.
9. Pause monitoring when the demonstration ends.

Catalog search/extraction is also verified with repeated modal interactions and sorting. Reload the rebuilt extension in `chrome://extensions` before recording. New recordings link a submit-button click to its actual form submission so one gesture is executed once. Existing saved/approved definitions are preserved; regenerate a draft from the recording to apply the new assembly, then review and approve it. The original blocked drafts are not silently rewritten.

Monitoring UI updates occur after the next scheduled check and reporting finish, plus up to five seconds for the visible-page refresh. This is scheduled sampling, not an instant stream of website changes. Reading the latest report during polling does not generate a report or consume an AI call.

## Follow-up verification

- Backend: 80 tests; frontend: 35 tests; extension: 15 tests. See `benchmarks/results/followup_20261215.json` for final check status.
- Live catalog generation: 35.746 seconds; Laptop execution: 1.388 seconds; Pro execution: 0.949 seconds. Four modal actions preserved and four structured records returned for each input, with differing contents. Prices in this recording are displayed text; currency threshold monitoring still requires an explicit typed currency contract.
- The deliberately broken fixture reproduces the original collapsed/reordered modal plan. It is explicitly labeled as fixture generation, with real recorder/browser/API behavior.
- The announcement integration also passed after the changes: actual 30-second scheduling, mutation, verified repair, comparison and notification with fixture models.
- Production monitoring browser check: two successful scheduled catalog runs, dashboard/detail updates without reload, latest persisted findings, editor preservation, zero page errors. Reporting was deterministic for this UI test; the catalog generation test separately used live Gemini.

Reproduce with `scripts/verify_catalog.py` (add `--live` for actual configured models) and `scripts/verify_monitoring_refresh.py <catalog-evidence-database>` after a frontend build. Each uses isolated artifact data, never the user's running database.

## Outstanding operational rehearsal

- Complete extension popup/start/stop/review/submission flow in the intended Chrome profile.
- Compile and actually execute the exact saved demonstration workflow.
- Record actual model/fallback and elapsed time; provider availability is not guaranteed.
- Show one scheduled change and one unchanged run with the correct notification link.
- Rehearse cleanup/restart with the existing isolated database. The combined startup script launched successfully during interactive testing; full presentation-machine cleanup remains outstanding.

No Phase 6 work is included in this checkpoint.
