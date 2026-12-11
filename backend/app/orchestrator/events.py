"""Execution event persistence and per-run asyncio SSE streaming hub."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.database.execution_repository import SQLiteRunEventRepository
from app.schemas.events import ExecutionEvent, RunEventType


class RunEventManager:
    """Persists run events and broadcasts live updates to SSE subscribers."""

    def __init__(self, repository: SQLiteRunEventRepository) -> None:
        self.repository = repository
        self._subscribers: dict[str, set[asyncio.Queue[ExecutionEvent | None]]] = defaultdict(
            set
        )
        self._closed_runs: set[str] = set()

    async def emit(
        self,
        run_id: str,
        event_type: RunEventType,
        node_id: str,
        status: str,
        message: str,
        duration_ms: int | None = None,
        metadata: dict[str, Any] | None = None,
        parent_node_id: str | None = None,
    ) -> ExecutionEvent:
        event = ExecutionEvent(
            id=f"re_{uuid4().hex[:12]}",
            run_id=run_id,
            sequence_number=1,
            event_type=event_type,
            timestamp=datetime.now(timezone.utc),
            node_id=node_id,
            parent_node_id=parent_node_id,
            status=status,
            message=message[:1000],
            duration_ms=duration_ms,
            metadata=metadata or {},
        )
        persisted = self.repository.append_event(event)

        for queue in list(self._subscribers.get(run_id, ())):
            await queue.put(persisted)

        return persisted

    async def close_run(self, run_id: str) -> None:
        """Signal active SSE streams that no further events will arrive for run_id."""
        self._closed_runs.add(run_id)
        for queue in list(self._subscribers.get(run_id, ())):
            await queue.put(None)

    def get_history(self, run_id: str, after_sequence: int = 0) -> list[ExecutionEvent]:
        return self.repository.list_for_run(run_id, after_sequence=after_sequence)

    async def subscribe(
        self, run_id: str, after_sequence: int = 0
    ) -> AsyncIterator[ExecutionEvent]:
        """Replay missed events and stream subsequent live events for run_id."""
        queue: asyncio.Queue[ExecutionEvent | None] = asyncio.Queue()
        self._subscribers[run_id].add(queue)
        last_seq = after_sequence

        try:
            history = self.repository.list_for_run(run_id, after_sequence=after_sequence)
            for evt in history:
                last_seq = max(last_seq, evt.sequence_number)
                yield evt

            terminal_types = {
                RunEventType.GENERATION_COMPLETED,
                RunEventType.GENERATION_FAILED,
                RunEventType.GENERATION_CANCELLED,
                RunEventType.EXECUTION_COMPLETED,
                RunEventType.EXECUTION_FAILED,
                RunEventType.EXECUTION_CANCELLED,
            }
            if run_id in self._closed_runs or any(
                evt.event_type in terminal_types for evt in history
            ):
                return

            while True:
                item = await queue.get()
                if item is None:
                    break
                if item.sequence_number <= last_seq:
                    continue
                last_seq = item.sequence_number
                yield item
                if item.event_type in terminal_types:
                    break
        finally:
            self._subscribers[run_id].discard(queue)
            if not self._subscribers[run_id]:
                self._subscribers.pop(run_id, None)
