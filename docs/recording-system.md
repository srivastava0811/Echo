# Echo Recording System

## Recording State Machine

The extension maintains consistent state across the background service worker, `chrome.storage.local`, popup UI, and page overlay:

- `idle`: Initial/cleared state; no event listeners are attached.
- `recording`: Active capture on a single authorized tab; persistent bottom-right overlay and `REC` badge visible.
- `paused`: Capture listeners detached; accumulated duration frozen; `PAUSED` overlay and `PAU` badge visible.
- `completed`: Recording stopped; sanitized event review list displayed in popup awaiting explicit user confirmation.
- `processing`: Submitting confirmed payload to `POST /api/v1/recordings`.
- `error`: Submission or authorization error surfaced cleanly without silent failures.

## Supported Captured Event Types

1. `click`: Interactive elements (`button`, `a[href]`, submit inputs, ARIA role targets).
2. `input`: Finalized text input completion on `change`, `blur`, or `Enter` (no raw keystroke logging).
3. `select`: Dropdown option selection (`selected_value`, `selected_label`).
4. `checkbox`: Checkbox toggle (`checked`).
5. `radio`: Radio group selection (`value`, `checked`).
6. `navigate`: Tab navigation (`chrome.tabs.onUpdated`) and SPA history/hash changes within authorized origins.
7. `submit`: Form submission (`submit_method`).
8. `scroll`: Debounced meaningful scrolling (`>= 150px` delta after `350ms` settle).
9. `extract`: Explicit **Extract Data** selection of a collection and confirmed fields. Captures observed selectors, field metadata and source context for trusted workflow assembly. Supported public-listing adapters cover Hugging Face models, Hacker News stories and Yahoo Finance stocks.

The authorized target list includes local port-8080 demo origins and the three public HTTPS origins; Chrome host permissions and runtime authorization are both required. Recording is separate from replay: approved workflows run in isolated Chromium without copying the user's signed-in Chrome session.

## Element Metadata & Selector Priority

Each element-bound event captures bounded metadata (`tag_name`, `element_id`, `role`, `accessible_name`, `associated_label`, `placeholder`, `input_type`, `name_attr`, `visible_text`, `test_id`, `surrounding_context`, `parent`) and ordered `ElementSelector[]` candidates:

1. `role` (`role[name="..."]`)
2. `label`
3. `test_id`
4. `placeholder`
5. `text`
6. `css` (preferring stable `#id`, `[data-testid]`, and `[name]` selectors over positional fallbacks)

## Backend Processing Pipeline

```text
Incoming RecordingCreateRequest
  -> PayloadSizeLimitMiddleware (413 if > 512 KB)
  -> Pydantic Schema Validation (422 on malformed/unsupported event types)
  -> User Confirmation Check (422 if user_confirmed_submission != true)
  -> Origin Allowlist Guard (403 if outside authorized_recording_origins)
  -> Second-Layer Privacy Sanitizer (drops sensitive/unrecognized inputs, redacts secrets/query params)
  -> Event Normalizer (UTC timestamps, selector deduplication & priority sort)
  -> Event Filter (overlay exclusion, input consolidation, duplicate click & small scroll removal)
  -> Sequence Renumbering (1..N)
  -> SQLiteRecordingRepository
```

`authorized_recording_origins` combines configured demo and execution origins. Demo origins remain separately identified for scheduling policy. Sensitive input exclusion and backend sanitization also apply to explicitly recorded evidence; selected webpage content is untrusted data, not an instruction to an agent. See [privacy and security](privacy-and-security.md).
