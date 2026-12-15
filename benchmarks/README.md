# Echo Benchmarks

These evaluations measure bounded prototype behavior. The full [methods, results and limitations](../docs/BENCHMARK_RESULTS.md) distinguish candidate decisions, real Chromium extraction fixtures and live-model demonstrations.

| Evaluation | Runner | Scope |
|---|---|---|
| Recovery decisions | `run_recovery_benchmark.py` | Six synthetic candidate scenarios; selector-only, deterministic, Tier 2 and fixture-agent policies. This does not measure full browser task completion. |
| Structured extraction | `run_extraction_benchmark.py` | Eleven real Chromium DOM fixtures. `--compare-baseline` also loads the frozen original extractor from Git history; typed metadata is a new requirement. |
| End-to-end Demo Lab | `../scripts/verify_phase5.py` | Real browser, API, database and scheduler; model fixtures by default, configured Gemini with `--live`. |
| Public listings | `../scripts/verify_huggingface.py`, `verify_hackernews.py`, `verify_yahoo.py` | Individual first-page demonstrations, with explicit `--live` model mode; not a broad compatibility benchmark. |

Run commands from the repository root after installing backend requirements and Chromium. Examples and provider/paid-call caveats are in the [developer commands](../README.md#developer-commands). Use new `artifacts/` output paths to preserve committed measurements in `results/`.

Tier 2 measurements used lexical/structural scoring; optional local embeddings were not installed. Fixture Recovery Agent calls are not live-model results. Small sample sizes, controlled mutations and local latencies do not establish general reliability or service-level guarantees.
