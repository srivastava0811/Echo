# Phase 5 benchmark results

Measured on the local Windows development machine on **December 14, 2026 (America/New_York)**. Raw UTC artifact timestamps cross midnight on December 15. These are small controlled engineering evaluations, not estimates of general web automation performance or competitor comparisons.

## Method and evidence

- [Recovery candidate decisions](../benchmarks/results/recovery_phase5.json): six fixed synthetic scenarios shared across four configurations. No scoring weights or ambiguity thresholds were weakened or tuned against these results.
- [Real-DOM extraction and frozen original extractor](../benchmarks/results/extraction_phase5.json): eleven Chromium DOM fixtures with known data and explicit valid/invalid expectations. These are the extraction regression cases, not an independent held-out dataset.
- [Repeated demonstration summary](../benchmarks/results/demo_phase5.json): two final live-model demonstrations and two earlier fixture-model integrations. Full browser recordings, workflows, SQLite state and event traces remain in the cited local `artifacts/phase5` directories.
- Automated test and visual evidence is retained under `artifacts/phase5-tests` and `artifacts/phase5-ui`; these generated directories are intentionally ignored by Git.

## Recovery baselines

| Configuration | Correct candidate decisions | Recoverable candidates selected | Safe stops on unsafe cases | Incorrect selections | Model calls |
|---|---:|---:|---:|---:|---:|
| A: original selector only | 3/6 | 1/4 | 2/2 | 0 | 0 |
| B: deterministic alternatives | 4/6 | 2/4 | 2/2 | 0 | 0 |
| Echo Tier 2 | 6/6 | 4/4 | 2/2 | 0 | 0 |
| Full policy with fixture Recovery Agent | 6/6 | 4/4 | 2/2 | 0 | 2 fixture calls |

The full-policy fixture recommended human review once. It did not treat that recommendation as successful task execution. Total measured candidate-evaluation durations were 0.03, 0.02, 1.18 and 2.52 ms respectively; these omit browser startup/action execution and are not end-to-end recovery latency. Tier 2 actually used **lexical/structural scoring**. MiniLM was unavailable, so no embedding accuracy, latency or Tier 3 reduction is claimed. Its optional lazy cached-only integration and bounded embedding cache are implemented; the existing lexical fallback remains in use.

These cases exercise unchanged selectors, removed IDs with preserved roles, changed button wording, changed input markup, ambiguous candidates and missing functionality. They do not establish broader recovery accuracy. Positional/structural/label Demo Lab mutations are available for further browser trials. The final live flagship specifically measured extraction-field repair, not AI-assisted action recovery.

## Extraction before and after

The original extractor was loaded from commit `e01b7576106ae2c12dbbc54e29e0e94434bbaf2f` without checking out or modifying the working tree. Both handlers were exercised on identical real DOM fixtures. Its source hash is recorded in JSON. The original code did not implement the newly introduced typed-field metadata; type-normalization comparison represents a new requirement, not a formerly supported feature regression.

| Validation metric | Original extractor | Phase 5 |
|---|---:|---:|
| Correct valid/invalid decisions | 4/11 | 11/11 |
| Invalid extractions incorrectly accepted | 7 | 0 |
| Safe detection of invalid cases | 0/7 | 7/7 |
| Complete required fields/types on accepted nonempty Phase 5 records | Unsupported typed contract | 3/3 records |
| Verified field-selector repair | Unsupported | 1 successful case |
| Incorrect verified repair | Not applicable | 0 |

The four valid cases are original structure, a renamed field with observed alternatives, a missing optional field, and a verified empty collection. The seven invalid cases are a missing required field, ambiguous replacements, a broken collection selector, invalid field type, incompatible currency, duplicate identities and hidden required information. A valid empty collection includes both visible container and explicit empty-state evidence. Tentative partial field repairs are reported separately and never counted as verified repairs or persisted as a monitoring baseline.

See raw per-case latency in the JSON. The current extractor performs visibility, uniqueness, type, currency and identity checks that the original extractor did not perform. This evaluation does not claim those checks improve extraction speed.

## Workflow generation and reuse

The first live evaluation pair contained one blocked workflow with a selectorless fill assertion and one successful complete demonstration. That failure was preserved and corrected using deterministic fill target/value evidence. An intermediate pair then passed 2/2. The final measured live pair passed **2/2**, each including real recorder capture, generation, compilation, explicit approval, original-input execution, changed-input execution, baseline establishment, two real scheduler dispatches, extraction repair, comparison, reporting and notification navigation.

| Final live measurement | Run 1 | Run 2 |
|---|---:|---:|
| Generation | 16,585 ms | 13,194 ms |
| Original input (`Aurora`) execution | 1,227 ms | 1,257 ms |
| Changed input (`Selector`) execution | 963 ms | 1,044 ms |
| Repaired extraction step | 231 ms | 233 ms |
| Report generation | 3,776 ms | 2,709 ms |
| Website mutation → persisted notification | 34,530 ms | 33,542 ms |
| Generation provider attempts | 10 | 9 |
| Report model | gemini-3.5-flash-lite | gemini-3.5-flash-lite |

Mutation-to-notification includes waiting for the actual 30-second schedule and report generation. Browser execution timings are measured separately from asynchronous reporting. The generation attempt counts include failed/fallback calls; they are not ten successful AI agents. HTTP 429 primary-model failures were actually observed. No claim is made that all configured models are available. Token usage and normalized fallback failures are retained in the summary/event evidence; cost fields are reference-rate estimates rather than verified billing.

Two earlier fixture-model integrations also passed 2/2 with real Chromium, SQLite and real 30-second scheduling. Their mock model timings must not be presented as live generation performance. The test bridge invokes production recording/selection code; the complete Chrome popup and installation flow remains a manual rehearsal.

## Monitoring and baseline integrity

Each final live run established a baseline with one matching synthetic announcement, then detected exactly one added announcement and two complete current records. It persisted a notification linking to the correct execution. A further unchanged run revalidated/reused stored repairs and produced no record changes. Removing required titles produced a failed/incomplete execution with no new snapshot.

Thus the measured flagship addition detection was 2/2, and unchanged-run false record discoveries were 0/2. This is a tiny controlled sample. Numeric threshold units/currencies, failure auto-pause, duplicate dispatch, pause/delete during execution, and lifespan restart with stale-lock cleanup are covered by behavioral tests, separately from these live announcement runs. No broad false-discovery rate or long-running scheduler reliability claim is supported.

## Failure history and limits

- Initial fixture runs deliberately lacked a reporter responder; Echo retained grounded deterministic fallback reports, while the original test's stricter report assertion failed. The success fixture was corrected and reporter-failure behavior remains separately tested.
- Simultaneous verification invocations initially collided on second-resolution artifact names. Unique timestamp/mode directories fixed this reproducibility issue.
- A fixture run spanning a host execution suspension exceeded its dispatch timeout and was retained as a failure. The backend/host must stay running and awake.
- The first live compiler failure and primary quota failures are retained; they were not removed from the development history.
- No live MiniLM comparison, broad held-out workflow dataset, live AI-assisted extraction repair, or extended multi-hour monitoring benchmark was performed.
- Comparison timings and notification-write-only timings were not separately instrumented. Do not infer them from the aggregate notification interval.

## Reproduction

From the repository root:

```powershell
.\backend\.venv\Scripts\python.exe benchmarks/run_recovery_benchmark.py --output benchmarks/results/recovery_phase5.json
.\backend\.venv\Scripts\python.exe benchmarks/run_extraction_benchmark.py --compare-baseline --output benchmarks/results/extraction_phase5.json
.\backend\.venv\Scripts\python.exe scripts/verify_phase5.py --repeats 2
.\backend\.venv\Scripts\python.exe scripts/verify_phase5.py --live --repeats 2
```

Setup and manual presentation procedures are in [DEMO_GUIDE.md](DEMO_GUIDE.md). A rerun may legitimately have different latencies or model/provider outcomes; preserve its actual result files.
