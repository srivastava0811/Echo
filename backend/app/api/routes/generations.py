"""Workflow generation run status and cancellation endpoints."""

from fastapi import APIRouter, Request

from app.core.exceptions import AppError
from app.schemas.events import GenerationRunRecord

router = APIRouter(prefix="/generations", tags=["generations"])


@router.get("/{generation_id}", response_model=GenerationRunRecord)
def get_generation_run(generation_id: str, request: Request) -> GenerationRunRecord:
    """Retrieve current status, summary, and usage telemetry of a workflow generation run."""
    run = request.app.state.generation_repo.get_by_id(generation_id)
    if run is None:
        raise AppError(
            code="GENERATION_NOT_FOUND",
            message=f"Generation run '{generation_id}' was not found.",
            status_code=404,
        )
    return run


@router.post("/{generation_id}/cancel", response_model=GenerationRunRecord)
async def cancel_generation_run(
    generation_id: str, request: Request
) -> GenerationRunRecord:
    """Cancel an active workflow generation run."""
    return await request.app.state.orchestrator.cancel_generation(generation_id)
