# Demonstration readiness and next fixes

Checkpoint: December 15, 2026 (America/New_York). This supplements the measured Phase 5 report with issues found during interactive testing.

## Current status

- The frontend runs at `http://localhost:3100`, API documentation at `http://127.0.0.1:8000/docs`, and the Demo Lab at `http://127.0.0.1:8080/`.
- The dedicated session preserves recordings and workflows in `artifacts/demo-session/echo.db`. Runtime data, API keys, browser artifacts and logs are excluded from Git.
- Workflow generation initially failed with `ConnectError` because the servers inherited the agent's network sandbox. Restarting the same session with authorized network access restored actual Gemini requests and generated a saved draft from the original recording. A configured API key alone does not establish connectivity.
- The repeated automated announcement scenario passed two final live-model runs. This does not establish that every generated catalog draft is valid.

## Known issues to fix before presenting the affected paths

| Priority | Issue | Observed behavior | Acceptance |
|---|---|---|---|
| P0 | Repeated catalog interactions lose chronology during generation | A recording opened/closed details before sorting and again afterward. The generated draft placed modal actions after sorting while citing the earlier clicks. Compilation correctly blocked approval. | Preserve correct event-to-step mapping and chronology for both sequences; regress this recording shape without weakening the approval gate. A completed generation must not imply a valid draft. |
| P1 | Monitoring pages show stale data | Dashboard and detail load on entry/manual refresh, without polling or monitor event subscriptions. Backend scheduled execution remains automatic. | Refresh run status, history and finished findings automatically without full-page loading flashes, overlapping requests, stale results or resetting an open editor. |
| P1 | Broad standalone result validation | A generated `results_updated` action only compares immediate before/after page text; as a separate action it cannot establish that a prior search/sort succeeded. | Attach specific checks to the action they verify, using observed selectors and values. Do not disable a check merely to obtain a passing run. |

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

Catalog search/extraction remains a supported alternative. Rehearse it separately; the repeated-modal draft is currently blocked. Until automatic refresh is implemented, use the monitoring page's circular-arrow button to display finished runs and disclose that UI limitation.

## Outstanding operational rehearsal

- Complete extension popup/start/stop/review/submission flow in the intended Chrome profile.
- Compile and actually execute the exact saved demonstration workflow.
- Record actual model/fallback and elapsed time; provider availability is not guaranteed.
- Show one scheduled change and one unchanged run with the correct notification link.
- Rehearse cleanup/restart with the existing isolated database. The combined startup script launched successfully during interactive testing; full presentation-machine cleanup remains outstanding.

No Phase 6 work is included in this checkpoint.
