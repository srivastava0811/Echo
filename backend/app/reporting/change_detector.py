"""Phase 3 deterministic snapshot-to-snapshot ChangeDetector implementation."""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.reporting.snapshot_comparator import compare_result_snapshots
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


class DeterministicSnapshotComparator(ChangeDetector):
    """Deterministic comparator bridging ResultSnapshots into ChangeSetRecord."""

    def compare_snapshots(
        self,
        previous: ResultSnapshot,
        current: ResultSnapshot,
    ) -> ChangeSetRecord:
        res = compare_result_snapshots(
            previous,
            current,
            current_execution_id=current.execution_id,
        )
        return ChangeSetRecord(
            baseline_snapshot_id=previous.id,
            current_snapshot_id=current.id,
            added=[c.current_record or {"key": c.record_key} for c in res.added],
            removed=[c.previous_record or {"key": c.record_key} for c in res.removed],
            modified=[
                {
                    "record_key": c.record_key,
                    "diffs": [d.model_dump(mode="json") for d in c.field_diffs],
                }
                for c in res.modified
            ],
            unchanged_count=res.unchanged_count,
        )
