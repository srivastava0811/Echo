# Echo Demo Lab guide

The local newsroom announcements and catalog records are synthetic. Public website demonstrations read the actual website listings. Browser recording, model generation, approval, Chromium execution, recovery, snapshots, scheduling, reports and notifications are real.

## Prerequisites and setup

Use Windows PowerShell from the repository root, Python 3.11+, Node/npm and Chrome. Keep the host awake and backend running throughout monitoring.

```powershell
python -m venv backend/.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\backend\.venv\Scripts\python.exe -m playwright install chromium
```

Run `npm.cmd install` separately in `frontend` and `extension`, then `npm.cmd run build` in `extension`. Configure `GEMINI_API_KEY` privately in `backend/.env`; use the existing example file. Model names are configuration, not guarantees of provider availability. Do not display the key on camera.

Start a dedicated session:

```powershell
.\scripts\Start-EchoDemo.ps1
```

This starts the backend on 8000, frontend on 3100 and website on 8080, using **`artifacts/demo-session/echo.db`**, separate from ordinary Echo data. Logs live beside that database. Existing occupied ports cause a clear error; stop the old service yourself before starting this session. Ctrl+C stops the processes started by the script. Use the default ports for the shipped extension, whose allowed demo origins and backend URL are intentionally restricted.

Manual alternatives, in separate terminals:

```powershell
# Backend, from backend/
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# Website, from demo/websites/product-catalog/
node server.mjs
# Frontend, from frontend/
npm.cmd run dev
```

Manual backend startup uses its configured database. It does not automatically select the isolated demo database.

Load `extension/dist` through Chrome's `chrome://extensions` → Developer mode → Load unpacked. Reload the extension after rebuilding it. Pin Echo Recorder. Keep the origin consistent: use `http://127.0.0.1:8080/announcements.html` throughout this sequence.

## Readiness

Open Echo Settings and select **Check components**. The probe checks backend/database, frontend, Demo Lab endpoint, scheduler, a real headless Chromium launch, extension build, and optional cached local embeddings. A configured AI provider is explicitly **configured but unverified**; the check makes no paid request. An extension build does not prove the extension is installed or active in Chrome.

Run the explicit live verification below to test the provider. During the recorded evaluation the configured primary returned HTTP 429 and fallback models completed generation/reporting. The successful final reporter model was `gemini-3.5-flash-lite`. Recheck before presenting; provider quotas can change.

Open `http://127.0.0.1:8080/control.html` in a separate tab. **Reset website** restores the three initial announcements and original markup. Control operations mutate website state only. They never create Echo outputs, reports, recovery decisions or notifications.

## Flagship sequence: AI Announcement Monitor

1. Reset the website in the control tab; open or refresh the announcement feed. Confirm the synthetic-data banner and three records.
2. In the Echo Recorder popup explicitly start recording on that tab.
3. Enter **Aurora** in Search announcements, then click **Apply Filters**. The original matching announcement should be visible.
4. Select **Extract Data** in the floating recorder. Click the visible announcement record, or focus a record with Tab and press Enter. Review `id`, `title`, `category`, `published_at`, `summary`, `status`; the date should use the date type. Confirm fields. Selection blocks the underlying website action. Escape/Cancel exits without adding an extraction event.
5. Stop recording. Inspect the recording review, including the explicit extraction specification and bounded context; submit it with confirmation.
6. Open the recording in Echo and generate the workflow. Observe the Interpreter, Builder and deterministic Workflow Compilation stages. Review the objective, input, actions, expected fields and validation notes.
7. Correct any blocking diagnostic using **Edit automation**. Selectors and field details are disclosed separately. Save for review, validate, then explicitly approve. Unsaved editor changes disable approval. A saved draft can still have blocking diagnostics; generation completion does not mean validation passed. No automatic replay is used to fabricate an extraction preview.
8. Run with **Aurora**, confirm execution, and inspect the real browser, structured result and historical baseline. Run with **Selector** as a changed input and confirm the different record. This proves reuse for this controlled task.
9. Enable monitoring with the **Aurora** input, the local 30-second demo interval, explicit recurring authorization and meaningful-change reporting. Wait for a real scheduled run. Visible Monitoring pages update automatically every five seconds; findings appear after execution/reporting finish. A clean unchanged run should not create a discovery.
10. In the separate control tab choose **Rename field selectors**, then **Publish synthetic announcement**. Leave Echo's workflow, input and results unchanged. The next browser navigation sees the changed real DOM and dataset.
11. Wait for the next scheduled run. Inspect validated observed-selector repairs, two complete records, a comparison showing **one addition**, a grounded report and the persisted notification. Open the notification and confirm it links to that execution.
12. Show the execution trace and monitoring history. Another unchanged run should produce no new discovery. Pause the monitor after presenting.

Do not edit/reapprove the workflow between establishing a baseline and the mutation demonstration: revisions intentionally require a new compatible baseline and monitor authorization.

## Measured pacing and presentation

The final two live tests measured generation at **16.585 s / 13.194 s**, original-input execution at **1.227 s / 1.257 s**, changed-input execution at **0.963 s / 1.044 s**, repaired extraction steps at **231 ms / 233 ms**, and mutation-to-notification at **34.530 s / 33.542 s**. The notification interval includes the real 30-second scheduler wait and reporting. These are two local samples, not service guarantees.

A concise presentation can follow: demonstrate → review and approve → reuse with changed input → enable monitoring → mutate the website → open the discovery and its evidence. Explain that the compiler, browser execution, comparison and scheduler are deterministic services; only the existing four agents perform AI work. Use scheduler waits to explain the value and inspect the baseline. No particular video duration is assumed.

## Additional controls and safe failures

The panel also changes IDs, labels, control position and collection structure; modifies/removes records; changes product prices; introduces ambiguous fields; and removes required titles. Refresh the website or allow the next workflow navigation to see the state.

- **Missing titles** must yield incomplete extraction and no replacement baseline.
- **Ambiguity** must stop or require correction; a plausible number or repeated element is not enough evidence.
- **Changed structure** can use an approved observed collection alternative when the same visible container and all required fields/identities validate.
- Unobserved extraction targets require review. Tier 2/Tier 3 invention of extraction sub-selectors is deliberately unavailable; use the correction editor when observed alternatives no longer establish equivalence.

## Reset

Website reset is non-destructive: select **Reset website**, then refresh the page. Website state is in memory and also resets when its server restarts.

To reset a dedicated Echo demo session, stop its services first, then explicitly confirm deletion:

```powershell
.\backend\.venv\Scripts\python.exe scripts/reset_demo.py artifacts/demo-session --confirm-delete-demo-state
```

This utility accepts only a marked isolated directory under this repository's `artifacts` tree and deletes only its `echo.db`, WAL and SHM files. That resets the isolated session's recordings, workflows, schedules, executions and notifications. It rejects ordinary backend database paths and unconfirmed deletion. Verification runs use new isolated artifact directories and need no database reset. Never clear `backend/data` for a presentation reset.

## Automated reproduction

```powershell
# Fixture models, actual recorder code, Chromium, database and timed scheduler
.\backend\.venv\Scripts\python.exe scripts/verify_phase5.py --repeats 2
# Actual configured models; makes provider requests
.\backend\.venv\Scripts\python.exe scripts/verify_phase5.py --live --repeats 2
```

The script allocates a separate loopback website port, captures real browser interactions through a test bridge to the production recorder/selection UI, submits the recording through the production API, generates/approves a workflow, executes changed inputs, waits for real scheduled runs, mutates the website, verifies repairs, comparison, reports, notifications and links, checks stored repair reuse, and rejects incomplete extraction from the baseline. Results, recordings, workflows and SQLite evidence are retained under `artifacts/phase5/<unique-run>/`. A failed assertion is retained as a failure; the script exits nonzero.

The bridge is test-only and is never shipped in `extension/dist`. Loading the complete extension, its popup, authorization and submission review in the presenter's Chrome profile remains a manual rehearsal step. Fixture-model results must never be presented as live model generation.

After a production build, `scripts/verify_phase5_ui.py <measured-demo-db>` renders Review/editor/results/canvas in light/dark modes, checks mobile width, readiness and mutation controls against a copy of evidence. It proxies API traffic to a separate local backend and never modifies the original evidence database.

## Backup: product catalog

The repeated-modal catalog regression records search, details open/close, sorting, another details open/close, and explicit extraction. Trusted assembly preserves all demonstrated control actions rather than collapsing nonadjacent clicks. Reload the rebuilt extension before a new recording; old saved drafts need regeneration/review to use the corrected assembly.

## Public website demonstrations

The extension and backend explicitly authorize these public websites alongside the local Demo Lab:

| Website | Start page | Extraction fields | Monitor condition |
|---|---|---|---|
| Hugging Face | [Recently created models](https://huggingface.co/models?sort=created) | `repository_name`, `repository_url` | New item discovered |
| Hacker News | [Newest stories](https://news.ycombinator.com/newest) | `story_title`, `article_url`, `story_url` | New item discovered |
| Yahoo Finance | [Most Active stocks](https://finance.yahoo.com/markets/stocks/most-active/) | `symbol`, `company`, `price`, `change`, `change_percent`, `volume`, `quote_url` | Selected field changes → `price` |

Reload Echo Recorder in `chrome://extensions` after building it and accept any requested site permissions. Refresh the target tab. Start recording, choose **Extract Data**, select a model card, story or stock row, confirm the fields, then stop and submit. Extraction selection blocks the underlying link action. Generate the workflow, review its validation and fields, explicitly approve, then run manually before authorizing monitoring.

Keep the identity field: `repository_url` for Hugging Face, `story_url` for Hacker News, and `symbol` for Yahoo. These distinguish records even when the listing order changes. The public demos support 15-second, 30-second and 60-second presets; other external websites retain a 15-minute minimum. The backend and host must remain running. Select **Every 15s (Demo)** and reauthorize the monitor to follow rapidly changing Hugging Face listings.

Each scenario samples the first page. Items leaving that page may appear as removals. Hugging Face includes community and test repositories, and new repositories or stories are not guaranteed on every check. Yahoo supplies the displayed quote timing; periodic checks are not an exchange tick stream. Rehearse while the relevant market is active. Price and daily change are numeric; percentage change uses percentage points with `%` metadata. Volume retains Yahoo's abbreviated text. Bare displayed prices have no inferred currency, so leave the currency/unit box empty for `price` conditions. Threshold rules apply to any matching extracted stock.

## Reading monitoring history

Changed runs show a highlighted **N changes** marker with added, updated and removed counts. Click it to expand that run's comparison: previous/current field values, new or removed record details, and a link to the previous validated run. Unchanged runs show **No changes**; baseline and unavailable comparisons have distinct labels. Historical runs are compared with their preceding compatible snapshot, never a newer run. If snapshots have expired under retention, comparison is unavailable.

Visible monitoring pages refresh every five seconds without closing expanded history. Expanding a comparison makes no AI call and does not generate a report. Notification rules can be narrower than all detected changes, so a history marker does not necessarily mean a notification was sent.

## Public website verification

These checks create isolated artifact databases and use actual website content. Add `--live` for configured Gemini generation; without it, generation uses labeled fixtures. The scheduled checks use deterministic reporting and pause their test monitor afterward.

```powershell
.\backend\.venv\Scripts\python.exe scripts/verify_huggingface.py --live
.\backend\.venv\Scripts\python.exe scripts/verify_hackernews.py --live
.\backend\.venv\Scripts\python.exe scripts/verify_yahoo.py --live
```

For a read-only browser check of existing local history, run `scripts/verify_monitor_history.py` with the backend Python interpreter. It requires a retained changed run and creates no executions or model calls. Network access, regional consent screens and provider quotas can affect live checks.

Use `http://127.0.0.1:8080/` and the same recorder flow: search **Laptop**, demonstrate product card extraction, then execute with **Monitor**. Review name, price and availability fields. For numeric price monitoring explicitly choose the currency type and **USD**; ambiguous currency is not inferred from a dollar sign alone. Set a threshold appropriate to the actual synthetic result, establish the baseline, authorize a local schedule, then select **Reduce product prices $25** in the control panel.

The catalog's existing `?variant=v2_changed` and `?variant=v3_ambiguous` controls remain available for action recovery and safe-stop practice. Changing a workflow's URL to add a variant is a revision requiring reapproval and a new baseline; use this as a separate backup demonstration rather than claiming the revision recovered an unchanged approved workflow.

## Troubleshooting and limitations

- **Quota/provider failure:** inspect actual attempted models and normalized failure statuses in generation/report events. Fallbacks have bounded attempts/time. Reporter failure preserves execution data and provides a deterministic report; disclose that fallback.
- **Compiler errors:** correct the draft before approval. An exact observed fill assertion can be supplied deterministically; modal/search intent without supporting evidence cannot be guessed.
- **No results:** verify the query and website state. Empty collection success needs both a visible container and explicit empty-state indicator. The default flagship uses nonempty results.
- **No notification:** check that a compatible baseline uses the same workflow version/input, the monitor is active, a scheduled run actually occurred, required fields are complete and reporting has finished.
- **Old approval after upgrading:** expanded approval hashing and compiler validation can return an incompatible workflow to draft. Review/reapprove it and explicitly reauthorize dependent monitors. Snapshot contract `1.1.0` prevents pre-hardening snapshots from silently becoming comparable baselines.
- **Missing local embeddings:** optional; lexical/structural Tier 2 remains operational. To evaluate MiniLM separately, install the `semantic` extra and prepare `SentenceTransformer('all-MiniLM-L6-v2')` once with network access before presenting. Runtime loading uses cached files only. No embedding accuracy improvement is claimed in this evaluation.
- **Sleeping/offline host:** autonomous monitoring stops with the backend or host. Missed dispatches use the existing coalescing policy; they are not an always-on cloud service.
- The startup script has syntax verification; manual startup and automated isolated server startup were exercised. Rehearse Ctrl+C/process cleanup and full Chrome extension installation on the exact presentation machine before recording.
