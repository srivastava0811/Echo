# Privacy and Security Architecture

Privacy and least-privilege execution are enforced functionally in both the Chrome extension and backend API:

## Chrome Extension Safeguards

- **Least-Privilege Manifest V3**: Requests only `storage`, `activeTab`, and `tabs`, plus `host_permissions` restricted to `http://localhost/*` and `http://127.0.0.1/*`.
- **No Incognito Recording**: `"incognito": "not_allowed"` in `manifest.json`, plus runtime `tab.incognito` checks.
- **Explicit Activation & Origin Allowlist**: Recording never starts automatically and is restricted by default to `http://localhost:8080` and `http://127.0.0.1:8080`. Navigating away from an authorized origin automatically pauses recording.
- **Sensitive & Unrecognized Input Exclusion**: Excludes `password`, `hidden`, and `file` inputs, `autocomplete` (`cc-*`, `*-password`, `one-time-code`), sensitive field names/labels (`password`, `card`, `cvv`, `token`, `secret`, `otp`, `2fa`, `ssn`, `cookie`, `session`), and unrecognized inputs lacking semantic identifiers.
- **No Raw Keystroke Logging**: Captures only finalized input values on `change`/`blur`/`Enter`.
- **Overlay Exclusion**: Events inside Echo's Shadow DOM overlay (`data-echo-extension="true"`) are excluded via `composedPath()` checks.
- **Explicit User Review**: Captured events are presented in the popup review list and require checking an explicit confirmation checkbox before `POST /api/v1/recordings` is sent.

## Backend Safeguards

- **Localhost Binding & Restricted CORS**: Binds to `127.0.0.1:8000` by default; CORS allows only configured local frontend origins (`localhost:3100`, `127.0.0.1:3100`) and local MV3 extension origins.
- **Payload & Event Bounds**: Rejects payloads over `524288` bytes (`413`) and recordings over `500` events (`422`).
- **Second-Layer Sanitization**: Re-validates origin allowlists, drops sensitive/unrecognized events, strips HTML tags/control chars, redacts JWTs, Bearer tokens, card-like digit sequences, and sensitive URL query parameters (`token`, `key`, `secret`, `password`, `code`, `otp`, `session`, `auth`).
- **Untrusted Webpage Data**: Recorded DOM text and URLs are treated strictly as inert data; workflow template expressions disallow arbitrary code execution (`only {{inputs.<id>}}` is valid).
- **Safe Logging**: Structured backend logs record recording IDs, origins, and event counts—never raw user input values or query strings.
