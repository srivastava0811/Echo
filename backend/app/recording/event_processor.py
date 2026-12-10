"""End-to-end backend recording processing pipeline."""

from datetime import datetime, timezone
from uuid import uuid4

from app.core.exceptions import AppError
from app.recording.event_filter import filter_events
from app.recording.event_normalizer import normalize_events
from app.recording.sanitizer import sanitize_events
from app.schemas.recording import (
    ProcessingStats,
    RecordingCreateRequest,
    RecordingSession,
    RecordingStatus,
    RecordingValidationResult,
)
from app.security.origin_guard import validate_authorized_recording_origins
from app.utils.urls import normalize_origin


def process_recording_request(
    payload: RecordingCreateRequest,
    allowed_demo_origins: list[str],
    max_events: int,
    *,
    require_user_confirmation: bool = True,
) -> RecordingSession:
    """Validate, sanitize, normalize, filter, and sequence an incoming recording."""
    if require_user_confirmation and not payload.user_confirmed_submission:
        raise AppError(
            code="CONFIRMATION_REQUIRED",
            message="User confirmation is required before submitting recording data.",
            status_code=422,
        )

    if len(payload.events) > max_events:
        raise AppError(
            code="TOO_MANY_EVENTS",
            message=f"Recording exceeds maximum allowed event count of {max_events}.",
            status_code=422,
        )

    validate_authorized_recording_origins(payload, allowed_demo_origins)

    recording_id = payload.id or f"rec_{uuid4().hex[:12]}"
    received_count = len(payload.events)

    sanitized = sanitize_events(payload.events)
    normalized = normalize_events(sanitized.events, recording_id=recording_id)
    filtered = filter_events(normalized)

    if not filtered:
        raise AppError(
            code="EMPTY_AFTER_FILTERING",
            message=(
                "No valid, non-sensitive events remained after sanitization and filtering."
            ),
            status_code=422,
        )

    resequenced = [
        event.model_copy(update={"sequence_number": index})
        for index, event in enumerate(filtered, start=1)
    ]

    stats = ProcessingStats(
        received_events=received_count,
        normalized_events=len(normalized),
        filtered_events=len(resequenced),
        redacted_fields=sanitized.redacted_fields,
        dropped_sensitive_events=sanitized.dropped_sensitive_events,
    )

    now_utc = datetime.now(timezone.utc)
    return RecordingSession(
        id=recording_id,
        name=payload.name,
        description=payload.description,
        status=RecordingStatus.COMPLETED,
        authorized_origin=normalize_origin(payload.authorized_origin),
        start_url=payload.start_url,
        started_at=payload.started_at,
        completed_at=payload.completed_at or now_utc,
        created_at=now_utc,
        duration_ms=payload.duration_ms,
        event_count=len(resequenced),
        events=resequenced,
        processing_stats=stats,
    )


def validate_recording_dry_run(
    payload: RecordingCreateRequest,
    allowed_demo_origins: list[str],
    max_events: int,
) -> RecordingValidationResult:
    """Dry-run the full validation & sanitization pipeline without persisting."""
    errors: list[str] = []
    warnings: list[str] = []

    try:
        session = process_recording_request(
            payload,
            allowed_demo_origins=allowed_demo_origins,
            max_events=max_events,
            require_user_confirmation=False,
        )
    except AppError as exc:
        errors.append(exc.message)
        return RecordingValidationResult(
            valid=False,
            errors=errors,
            warnings=warnings,
            received_event_count=len(payload.events),
            valid_event_count=0,
            processing_stats=None,
        )

    if session.processing_stats.dropped_sensitive_events > 0:
        warnings.append(
            f"Dropped {session.processing_stats.dropped_sensitive_events} sensitive or unrecognized event(s)."
        )
    if session.processing_stats.redacted_fields > 0:
        warnings.append(
            f"Redacted {session.processing_stats.redacted_fields} sensitive field value(s)."
        )

    return RecordingValidationResult(
        valid=True,
        errors=[],
        warnings=warnings,
        received_event_count=session.processing_stats.received_events,
        valid_event_count=session.event_count,
        processing_stats=session.processing_stats,
    )
