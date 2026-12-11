"""In-memory cancellation registry for active generation and execution tasks."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field


@dataclass
class RunControlRegistry:
    """Tracks active asyncio tasks and cancellation flags keyed by run/entity ID."""

    tasks: dict[str, asyncio.Task[None]] = field(default_factory=dict)
    cancelled_ids: set[str] = field(default_factory=set)

    def register_task(self, key: str, task: asyncio.Task[None]) -> None:
        self.tasks[key] = task

        def _cleanup(_done: asyncio.Task[None]) -> None:
            self.tasks.pop(key, None)

        task.add_done_callback(_cleanup)

    def request_cancel(self, key: str) -> bool:
        self.cancelled_ids.add(key)
        task = self.tasks.get(key)
        if task is not None and not task.done():
            task.cancel()
            return True
        return False

    def is_cancelled(self, key: str) -> bool:
        return key in self.cancelled_ids
