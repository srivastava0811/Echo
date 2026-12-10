"""Origin allowlist enforcement for authorized demonstration websites."""

from app.core.exceptions import AppError
from app.schemas.recording import RecordingCreateRequest
from app.utils.urls import normalize_origin


def validate_authorized_recording_origins(
    payload: RecordingCreateRequest,
    allowed_origins: list[str],
) -> None:
    """Ensure recording origin, start_url, and every event URL belong to allowed demo origins."""
    normalized_allowed = {normalize_origin(origin) for origin in allowed_origins}

    try:
        rec_origin = normalize_origin(payload.authorized_origin)
        start_origin = normalize_origin(payload.start_url)
    except ValueError as exc:
        raise AppError(
            code="INVALID_ORIGIN",
            message=str(exc),
            status_code=422,
        ) from exc

    if rec_origin not in normalized_allowed or start_origin not in normalized_allowed:
        raise AppError(
            code="UNAUTHORIZED_ORIGIN",
            message="Recording origin is not in the authorized demonstration website allowlist.",
            status_code=403,
            details={"authorized_origin": rec_origin, "start_origin": start_origin},
        )

    for event in payload.events:
        try:
            event_origin = normalize_origin(event.page_url)
        except ValueError as exc:
            raise AppError(
                code="INVALID_EVENT_URL",
                message=f"Event '{event.id}' has an invalid page_url.",
                status_code=422,
            ) from exc
        if event_origin not in normalized_allowed:
            raise AppError(
                code="UNAUTHORIZED_ORIGIN",
                message=f"Event '{event.id}' references an unauthorized origin.",
                status_code=403,
                details={"event_id": event.id, "event_origin": event_origin},
            )
