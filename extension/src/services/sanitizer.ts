const SENSITIVE_INPUT_TYPES = new Set(["password", "hidden", "file"]);
const ALLOWED_TEXT_INPUT_TYPES = new Set([
  "text",
  "search",
  "number",
  "checkbox",
  "radio",
  "submit",
  "button",
]);

const SENSITIVE_FIELD_KEYWORDS = [
  "password",
  "passwd",
  "pwd",
  "passcode",
  "pin",
  "secret",
  "token",
  "jwt",
  "bearer",
  "apikey",
  "api_key",
  "api-key",
  "auth",
  "cookie",
  "session",
  "otp",
  "2fa",
  "mfa",
  "verification",
  "credit",
  "card",
  "cvv",
  "cvc",
  "expiry",
  "iban",
  "ssn",
  "social_security",
];

const SENSITIVE_AUTOCOMPLETE_PREFIXES = ["cc-", "new-password", "current-password", "one-time-code"];

const SENSITIVE_QUERY_KEYS = new Set([
  "token",
  "access_token",
  "refresh_token",
  "id_token",
  "api_key",
  "apikey",
  "key",
  "secret",
  "password",
  "passwd",
  "pwd",
  "code",
  "otp",
  "session",
  "session_id",
  "sid",
  "auth",
  "jwt",
  "signature",
  "sig",
]);

const JWT_RE = /eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+/g;
const BEARER_RE = /Bearer\s+[A-Za-z0-9._-]+/gi;
const CARD_LIKE_RE = /\b(?:\d[ -]*?){13,19}\b/g;
const HTML_TAG_RE = /<[^>]+>/g;

export function sanitizeText(raw: string | null | undefined, maxLength = 300): string | null {
  if (raw === null || raw === undefined) {
    return null;
  }
  let cleaned = raw.replace(HTML_TAG_RE, " ");
  cleaned = cleaned.replace(/[\x00-\x09\x0b-\x1f\x7f]/g, " ");
  cleaned = cleaned.replace(/\s+/g, " ").trim();
  cleaned = cleaned.replace(JWT_RE, "[REDACTED_JWT]");
  cleaned = cleaned.replace(BEARER_RE, "Bearer [REDACTED]");
  cleaned = cleaned.replace(CARD_LIKE_RE, "[REDACTED_CARD]");
  if (cleaned.length > maxLength) {
    cleaned = cleaned.slice(0, maxLength);
  }
  return cleaned;
}

export function sanitizeUrl(rawUrl: string): string {
  try {
    const parsed = new URL(rawUrl);
    const nextParams = new URLSearchParams();
    parsed.searchParams.forEach((value, key) => {
      const lowered = key.toLowerCase();
      const isSensitiveKey =
        SENSITIVE_QUERY_KEYS.has(lowered) ||
        ["token", "secret", "password", "auth", "otp"].some((kw) => lowered.includes(kw));
      if (isSensitiveKey) {
        nextParams.set(key, "[REDACTED]");
      } else {
        nextParams.set(key, sanitizeText(value, 200) || "");
      }
    });
    parsed.search = nextParams.toString();
    parsed.hash = "";
    parsed.username = "";
    parsed.password = "";
    return parsed.toString();
  } catch {
    return rawUrl;
  }
}

export function isSensitiveOrUnrecognizedField(
  element: Element,
  associatedLabelText?: string | null
): boolean {
  const tag = element.tagName.toLowerCase();

  if (element instanceof HTMLInputElement) {
    const type = (element.type || "text").toLowerCase();
    if (SENSITIVE_INPUT_TYPES.has(type)) {
      return true;
    }
    if (!ALLOWED_TEXT_INPUT_TYPES.has(type)) {
      return true;
    }

    const autocomplete = (element.getAttribute("autocomplete") || "").toLowerCase();
    if (SENSITIVE_AUTOCOMPLETE_PREFIXES.some((prefix) => autocomplete.includes(prefix))) {
      return true;
    }
  }

  const inspectionStrings = [
    element.getAttribute("id"),
    element.getAttribute("name"),
    element.getAttribute("aria-label"),
    element.getAttribute("placeholder"),
    element.getAttribute("data-testid"),
    element.getAttribute("data-test-id"),
    associatedLabelText || null,
  ]
    .filter((v): v is string => Boolean(v))
    .map((v) => v.toLowerCase());

  if (
    inspectionStrings.some((candidate) =>
      SENSITIVE_FIELD_KEYWORDS.some((kw) => candidate.includes(kw))
    )
  ) {
    return true;
  }

  // Exclude unrecognized text inputs/textareas that lack any semantic identifier.
  if (tag === "input" || tag === "textarea") {
    const inputType =
      element instanceof HTMLInputElement ? (element.type || "text").toLowerCase() : "text";
    if (inputType === "text" || inputType === "search" || inputType === "number") {
      const hasSemanticIdentifier = Boolean(
        element.getAttribute("id") ||
          element.getAttribute("name") ||
          element.getAttribute("aria-label") ||
          element.getAttribute("placeholder") ||
          element.getAttribute("data-testid") ||
          element.getAttribute("data-test-id") ||
          associatedLabelText
      );
      if (!hasSemanticIdentifier) {
        return true;
      }
    }
  }

  return false;
}
