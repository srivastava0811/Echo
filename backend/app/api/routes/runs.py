"""Real-time Server-Sent Events (SSE) and history endpoints for generation/execution runs."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from fastapi import APIRouter, Query, Request
from fastapi.responses import StreamingResponse

from app.schemas.events import ExecutionEvent

router = APIRouter(prefix="/runs", tags=["runs"])


@router.get("/{run_id}/events/history", response_model=list[ExecutionEvent])
def get_run_events_history(
    run_id: str,
    request: Request,
    after_sequence: int = Query(default=0, ge=0),
) -> list[ExecutionEvent]:
    """Return persisted events for a generation or execution run in sequence order."""
    return request.app.state.event_manager.get_history(
        run_id, after_sequence=after_sequence
    )


@router.get("/{run_id}/events")
async def stream_run_events(
    run_id: str,
    request: Request,
    after_sequence: int = Query(default=0, ge=0),
) -> StreamingResponse:
    """Stream run events via Server-Sent Events with deterministic sequence replay."""
    event_manager = request.app.state.event_manager

    async def _sse_generator() -> AsyncIterator[str]:
        stream = event_manager.subscribe(run_id, after_sequence=after_sequence)
        try:
            async for evt in stream:
                if await request.is_disconnected():
                    break
                payload = evt.model_dump_json()
                yield f"id: {evt.sequence_number}\nevent: {evt.event_type.value}\ndata: {payload}\n\n"
        except asyncio.CancelledError:
            pass

    return StreamingResponse(
        _sse_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
