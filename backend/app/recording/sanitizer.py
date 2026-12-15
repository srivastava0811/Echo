"""Second-layer privacy sanitization and untrusted webpage content cleanup."""

from dataclasses import dataclass
import re
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from app.schemas.recording import BrowserEvent, BrowserEventType, RecordedEventParameters
from app.schemas.selector import ElementMetadata

_SENSITIVE_INPUT_TYPES = frozenset({"password", "hidden", "file"})
_ALLOWED_TEXT_INPUT_TYPES = frozenset({"text", "search", "number"})

_SENSITIVE_FIELD_KEYWORDS = (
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
)

_SENSITIVE_QUERY_KEYS = frozenset(
    {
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
    }
)

_JWT_RE = re.compile(r"eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")
_BEARER_RE = re.compile(r"Bearer\s+[A-Za-z0-9._-]+", re.IGNORECASE)
_CARD_LIKE_RE = re.compile(r"\b(?:\d[ -]*?){13,19}\b")
_HTML_TAG_RE = re.compile(r"<[^>]+>")


@dataclass
class SanitizationResult:
    """Output from backend privacy sanitization."""

    events: list[BrowserEvent]
    redacted_fields: int
    dropped_sensitive_events: int


def sanitize_url(url: str) -> tuple[str, int]:
    """Redact sensitive query parameter values in URLs."""
    parsed = urlparse(url)
    redactions = int(bool(parsed.fragment)) + int(bool(parsed.username or parsed.password))
    safe_netloc = parsed.netloc.rsplit("@", 1)[-1]
    sanitized_pairs: list[tuple[str, str]] = []
    for k, v in parse_qsl(parsed.query, keep_blank_values=True):
        lowered = k.lower()
        if lowered in _SENSITIVE_QUERY_KEYS or any(
            kw in lowered for kw in ("token", "secret", "password", "auth", "otp")
        ):
            sanitized_pairs.append((k, "[REDACTED]"))
            redactions += 1
        else:
            clean_v, text_redactions = sanitize_text(v, max_length=256)
            sanitized_pairs.append((k, clean_v or ""))
            redactions += text_redactions

    rebuilt = urlunparse(
        (
            parsed.scheme,
            safe_netloc,
            parsed.path,
            parsed.params,
            urlencode(sanitized_pairs),
            "",
        )
    )
    return rebuilt, redactions


def sanitize_text(text: str | None, max_length: int = 300) -> tuple[str | None, int]:
    """Strip HTML tags, control chars, and credential patterns from untrusted text."""
    if text is None:
        return None, 0

    redactions = 0
    cleaned = _HTML_TAG_RE.sub(" ", text)
    cleaned = "".join(ch for ch in cleaned if ch == "\n" or ord(ch) >= 32)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()

    if _JWT_RE.search(cleaned):
        cleaned = _JWT_RE.sub("[REDACTED_JWT]", cleaned)
        redactions += 1
    if _BEARER_RE.search(cleaned):
        cleaned = _BEARER_RE.sub("Bearer [REDACTED]", cleaned)
        redactions += 1
    if _CARD_LIKE_RE.search(cleaned):
        cleaned = _CARD_LIKE_RE.sub("[REDACTED_CARD]", cleaned)
        redactions += 1

    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length]
    return cleaned, redactions


def _element_matches_sensitive_keyword(element: ElementMetadata) -> bool:
    candidates = [
        element.element_id,
        element.name_attr,
        element.accessible_name,
        element.associated_label,
        element.placeholder,
        element.test_id,
    ]
    joined = " ".join(c.lower() for c in candidates if c)
    return any(kw in joined for kw in _SENSITIVE_FIELD_KEYWORDS)


def _is_unrecognized_input(element: ElementMetadata) -> bool:
    tag = element.tag_name.lower()
    if tag == "textarea":
        has_semantic_id = any(
            [
                element.element_id,
                element.name_attr,
                element.accessible_name,
                element.associated_label,
                element.placeholder,
                element.test_id,
                element.role in {"textbox", "searchbox"},
            ]
        )
        return not has_semantic_id

    if tag != "input":
        return True

    input_type = (element.input_type or "text").lower()
    if input_type not in _ALLOWED_TEXT_INPUT_TYPES:
        return True

    has_semantic_id = any(
        [
            element.element_id,
            element.name_attr,
            element.accessible_name,
            element.associated_label,
            element.placeholder,
            element.test_id,
            element.role in {"textbox", "searchbox", "spinbutton"},
        ]
    )
    return not has_semantic_id


def sanitize_events(events: list[BrowserEvent]) -> SanitizationResult:
    """Apply backend privacy filtering and redaction across all incoming events."""
    safe_events: list[BrowserEvent] = []
    redacted_fields = 0
    dropped_sensitive_events = 0

    for event in events:
        if event.element is not None:
            input_type = (event.element.input_type or "").lower()
            if input_type in _SENSITIVE_INPUT_TYPES:
                dropped_sensitive_events += 1
                continue
            if _element_matches_sensitive_keyword(event.element):
                dropped_sensitive_events += 1
                continue
            if event.type == BrowserEventType.INPUT and _is_unrecognized_input(
                event.element
            ):
                dropped_sensitive_events += 1
                continue

        clean_page_url, url_redactions = sanitize_url(event.page_url)
        redacted_fields += url_redactions

        clean_title, title_redactions = sanitize_text(event.page_title, max_length=240)
        redacted_fields += title_redactions

        clean_context, ctx_redactions = sanitize_text(
            event.semantic_context, max_length=300
        )
        redacted_fields += ctx_redactions

        clean_params = _sanitize_parameters(event.parameters)
        redacted_fields += clean_params[1]

        clean_element = event.element
        if clean_element is not None:
            clean_element, el_redactions = _sanitize_element_metadata(clean_element)
            redacted_fields += el_redactions

        structural_context = event.structural_context
        if structural_context:
            updates = {}
            for key in ("container_tag", "container_selector", "nearby_heading"):
                cleaned, count = sanitize_text(getattr(structural_context, key), max_length=300 if key == "container_selector" else 160)
                updates[key] = cleaned
                redacted_fields += count
            updates["child_tags"] = [tag for tag in structural_context.child_tags if re.fullmatch(r"[a-z][a-z0-9-]{0,39}", tag)]
            structural_context = structural_context.model_copy(update=updates)

        safe_events.append(
            event.model_copy(
                update={
                    "page_url": clean_page_url,
                    "page_title": clean_title,
                    "semantic_context": clean_context,
                    "parameters": clean_params[0],
                    "element": clean_element,
                    "structural_context": structural_context,
                }
            )
        )

    return SanitizationResult(
        events=safe_events,
        redacted_fields=redacted_fields,
        dropped_sensitive_events=dropped_sensitive_events,
    )


def _sanitize_parameters(
    params: RecordedEventParameters,
) -> tuple[RecordedEventParameters, int]:
    redactions = 0
    updates: dict[str, object] = {}

    if params.extraction:
        extraction = params.extraction.model_copy(deep=True)
        # No sample data or arbitrary DOM is accepted. Sanitize all selector/label evidence.
        for key in ("collection_selector", "collection_container", "identity_field"):
            clean, count = sanitize_text(getattr(extraction, key), max_length=300)
            setattr(extraction, key, clean)
            redactions += count
        extraction.fields = {sanitize_text(k, 64)[0] or "field": sanitize_text(v, 300)[0] or ":not(*)" for k, v in extraction.fields.items()}
        extraction.collection_alternatives = [sanitize_text(v, 300)[0] or ":not(*)" for v in extraction.collection_alternatives]
        for spec in extraction.field_specs.values():
            spec.label, count = sanitize_text(spec.label, 120)
            redactions += count
            spec.selector_alternatives = [sanitize_text(v, 300)[0] or ":not(*)" for v in spec.selector_alternatives]
        updates["extraction"] = extraction

    if params.url is not None:
        clean_url, count = sanitize_url(params.url)
        updates["url"] = clean_url
        redactions += count

    for field_name, max_len in (
        ("value", 2000),
        ("selected_value", 500),
        ("selected_label", 500),
    ):
        raw = getattr(params, field_name)
        if raw is not None:
            cleaned, count = sanitize_text(raw, max_length=max_len)
            updates[field_name] = cleaned
            redactions += count

    return params.model_copy(update=updates), redactions


def _sanitize_element_metadata(
    element: ElementMetadata,
) -> tuple[ElementMetadata, int]:
    redactions = 0
    updates: dict[str, object] = {}
    for field_name, max_len in (
        ("accessible_name", 240),
        ("associated_label", 240),
        ("placeholder", 240),
        ("visible_text", 300),
        ("surrounding_context", 300),
    ):
        raw = getattr(element, field_name)
        if raw is not None:
            cleaned, count = sanitize_text(raw, max_length=max_len)
            updates[field_name] = cleaned
            redactions += count
    return element.model_copy(update=updates), redactions
