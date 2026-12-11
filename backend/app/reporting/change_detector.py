"""Phase 3 Change Detection interface contract (not active in Phase 2)."""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.schemas.future_contracts import ChangeSetRecord, ResultSnapshot


class ChangeDetector(ABC):
    """Contract for Phase 3 snapshot-to-snapshot semantic & structured change detection."""

    @abstractmethod
    def compare_snapshots(
        self,
        previous: ResultSnapshot,
        current: ResultSnapshot,
    ) -> ChangeSetRecord:
        """Compare two comparable ResultSnapshots and produce a structured ChangeSetRecord."""


class Phase3ChangeDetectorUnavailable(ChangeDetector):
    """Explicit guard communicating that change detection activates in Phase 3."""

    def compare_snapshots(
        self,
        previous: ResultSnapshot,
        current: ResultSnapshot,
    ) -> ChangeSetRecord:
        raise NotImplementedError(
            "Automated change detection is scheduled for Phase 3."
        )
