"""Recording CRUD and dry-run validation endpoints."""

from fastapi import APIRouter, Request, Response, status

from app.schemas.events import GenerationStartResponse
from app.schemas.recording import (
    RecordingCreateRequest,
    RecordingListResponse,
    RecordingSession,
    RecordingValidationResult,
)
from app.services.recording_service import RecordingService

router = APIRouter(prefix="/recordings", tags=["recordings"])


def _get_service(request: Request) -> RecordingService:
    return RecordingService(
        repository=request.app.state.repository,
        settings=request.app.state.settings,
    )


@router.post(
    "",
    response_model=RecordingSession,
    status_code=status.HTTP_201_CREATED,
)
def create_recording(
    payload: RecordingCreateRequest,
    request: Request,
) -> RecordingSession:
    """Validate, sanitize, process, and store a user-confirmed recording."""
    return _get_service(request).create_recording(payload)


@router.get("", response_model=RecordingListResponse)
def list_recordings(request: Request) -> RecordingListResponse:
    """List all stored recordings ordered newest-first."""
    return _get_service(request).list_recordings()


@router.get("/{recording_id}", response_model=RecordingSession)
def get_recording(recording_id: str, request: Request) -> RecordingSession:
    """Retrieve full details and ordered events for a single recording."""
    return _get_service(request).get_recording(recording_id)


@router.delete("/{recording_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_recording(recording_id: str, request: Request) -> Response:
    """Delete a stored recording permanently."""
    _get_service(request).delete_recording(recording_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/validate", response_model=RecordingValidationResult)
def validate_recording(
    payload: RecordingCreateRequest,
    request: Request,
) -> RecordingValidationResult:
    """Dry-run recording schema, origin, and privacy sanitization checks."""
    return _get_service(request).validate_recording(payload)


@router.post(
    "/{recording_id}/generate",
    response_model=GenerationStartResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def generate_workflow_from_recording(
    recording_id: str,
    request: Request,
) -> GenerationStartResponse:
    """Start the Interpreter -> Workflow Builder generation pipeline for a recording."""
    orchestrator = request.app.state.orchestrator
    return await orchestrator.start_generation(recording_id)
