# Privacy and Security Architecture

Privacy and least-privilege execution are enforced functionally in both the Chrome extension and backend API:

## Chrome Extension Safeguards

- **Scoped Manifest V3**: Requests `storage`, `activeTab`, `tabs` and `scripting`. Host permissions cover `http://localhost/*`, `http://127.0.0.1/*`, `https://huggingface.co/*`, `https://news.ycombinator.com/*` and `https://finance.yahoo.com/*`. Runtime checks further constrain authorized origins.
- **No Incognito Recording**: `"incognito": "not_allowed"` in `manifest.json`, plus runtime `tab.incognito` checks.
- **Explicit Activation & Origin Allowlist**: Recording never starts automatically. Default authorized origins are the two local port-8080 origins and the three public HTTPS origins above. Navigating away from an authorized origin automatically pauses recording. Demo control pages are excluded from recording.
- **Sensitive & Unrecognized Input Exclusion**: Excludes `password`, `hidden`, and `file` inputs, `autocomplete` (`cc-*`, `*-password`, `one-time-code`), sensitive field names/labels (`password`, `card`, `cvv`, `token`, `secret`, `otp`, `2fa`, `ssn`, `cookie`, `session`), and unrecognized inputs lacking semantic identifiers.
- **No Raw Keystroke Logging**: Captures only finalized input values on `change`/`blur`/`Enter`.
- **Overlay Exclusion**: Events inside Echo's Shadow DOM overlay (`data-echo-extension="true"`) are excluded via `composedPath()` checks.
- **Explicit User Review**: Captured events are presented in the popup review list and require checking an explicit confirmation checkbox before `POST /api/v1/recordings` is sent.

## Backend Safeguards

- **Localhost Binding & Restricted CORS**: Binds to `127.0.0.1:8000` by default; CORS allows only configured local frontend origins (`localhost:3100`, `127.0.0.1:3100`) and local MV3 extension origins.
  Development mode permits Chrome extension origins matching a configured regex; it does not attest that a caller is Echo Recorder. Explicit extension IDs can be configured, and this local prototype should not be exposed as a multi-user public API.
- **Payload & Event Bounds**: Rejects payloads over `524288` bytes (`413`) and recordings over `500` events (`422`).
- **Second-Layer Sanitization**: Re-validates origin allowlists, drops sensitive/unrecognized events, strips HTML tags/control chars, redacts JWTs, Bearer tokens, card-like digit sequences, and sensitive URL query parameters (`token`, `key`, `secret`, `password`, `code`, `otp`, `session`, `auth`).
- **Untrusted Webpage Data**: Recorded DOM text and URLs are treated strictly as inert data; workflow template expressions disallow arbitrary code execution (`only {{inputs.<id>}}` is valid).
- **Safe Logging**: Structured backend logs record recording IDs, origins, and event counts—never raw user input values or query strings.

## Approval, Execution and Monitoring

- Strict workflow schemas and backend-assigned permissions constrain execution. Material edits invalidate the approval hash; recurring runs require separate authorization.
- Chromium uses fresh contexts without importing the user's browser profile/cookies. Document navigation outside authorized execution origins is blocked; arbitrary workflow JavaScript/Python is unsupported.
- Recovery operates within policy budgets and supplied candidates. Uncertain cases can stop or require human review, and repair reuse requires outcome validation.
- Only validated comparable outputs establish snapshots. Historical comparisons use a preceding compatible baseline; retained data may expire.
- The local scheduler requires an available backend/host. Notifications are in-app. This prototype does not provide a hosted multi-user security boundary or security certification.

## Local Storage and External Processing

Chrome recording state and backend SQLite records are local. Sanitized recording/context data is sent to Gemini for workflow generation; relevant execution evidence can also be sent for AI recovery and reporting. Sanitization reduces exposure but cannot guarantee recognition of every private value. Record only intended information and keep API keys out of Git. Deterministic execution, comparison and summaries do not inherently require a model call.
