"""Recording service orchestrating validation, processing, and persistence."""

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.logging import get_logger
from app.database.base import RecordingRepository
from app.recording.event_processor import (
    process_recording_request,
    validate_recording_dry_run,
)
from app.schemas.recording import (
    RecordingCreateRequest,
    RecordingListResponse,
    RecordingSession,
    RecordingValidationResult,
)

logger = get_logger("echo.services.recording")


class RecordingService:
    """Coordinates Phase 1 recording ingestion, validation, retrieval, and deletion."""

    def __init__(self, repository: RecordingRepository, settings: Settings) -> None:
        self.repository = repository
        self.settings = settings

    def create_recording(self, payload: RecordingCreateRequest) -> RecordingSession:
        session = process_recording_request(
            payload=payload,
            allowed_demo_origins=self.settings.authorized_recording_origins,
            max_events=self.settings.max_recording_events,
            require_user_confirmation=True,
        )
        stored = self.repository.create(session)
        logger.info(
            "Stored recording session",
            extra={
                "recording_id": stored.id,
                "event_count": stored.event_count,
                "authorized_origin": stored.authorized_origin,
                "redacted_fields": stored.processing_stats.redacted_fields,
                "dropped_sensitive_events": stored.processing_stats.dropped_sensitive_events,
            },
        )
        return stored

    def list_recordings(self) -> RecordingListResponse:
        items = self.repository.list_summaries()
        return RecordingListResponse(items=items, total=len(items))

    def get_recording(self, recording_id: str) -> RecordingSession:
        session = self.repository.get_by_id(recording_id)
        if session is None:
            raise AppError(
                code="RECORDING_NOT_FOUND",
                message=f"Recording '{recording_id}' was not found.",
                status_code=404,
            )
        return session

    def delete_recording(self, recording_id: str) -> None:
        deleted = self.repository.delete_by_id(recording_id)
        if not deleted:
            raise AppError(
                code="RECORDING_NOT_FOUND",
                message=f"Recording '{recording_id}' was not found.",
                status_code=404,
            )
        logger.info("Deleted recording session", extra={"recording_id": recording_id})

    def validate_recording(
        self, payload: RecordingCreateRequest
    ) -> RecordingValidationResult:
        return validate_recording_dry_run(
            payload=payload,
            allowed_demo_origins=self.settings.authorized_recording_origins,
            max_events=self.settings.max_recording_events,
        )
