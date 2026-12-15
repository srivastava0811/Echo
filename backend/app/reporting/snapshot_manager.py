"""Comparable structured result snapshot creation & retention manager."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from typing import Any
from uuid import uuid4

from app.database.execution_repository import SQLiteSnapshotRepository
from app.schemas.execution import (
    ExecutionRecord,
    ExecutionStatus,
    OutcomeValidationStatus,
)
from app.schemas.future_contracts import ResultSnapshot
from app.schemas.workflow import MonitoringPreferences


def compute_input_fingerprint(sanitized_inputs: dict[str, Any]) -> str:
    """Deterministic SHA-256 fingerprint over workflow execution inputs."""
    encoded = json.dumps(sanitized_inputs, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return hashlib.sha256(encoded).hexdigest()


def maybe_create_snapshot(
    record: ExecutionRecord,
    *,
    monitoring: MonitoringPreferences,
    repo: SQLiteSnapshotRepository,
) -> tuple[ResultSnapshot, str | None] | None:
    """Persist a comparable ResultSnapshot only when execution completed and validated."""
    if record.status not in (ExecutionStatus.SUCCEEDED, ExecutionStatus.COMPLETED):
        return None
    if not record.extracted_outputs or any(not out.valid or out.completeness not in {"complete", "empty"} for out in record.extracted_outputs):
        return None
    from app.reporting.snapshot_comparator import _extract_record_key
    for out in record.extracted_outputs:
        if isinstance(out.value, list) and out.value:
            if not all(isinstance(item, dict) for item in out.value):
                return None
            identities = [_extract_record_key(item, out.identity_field) for item in out.value]
            if any(key is None for key in identities) or len(set(identities)) != len(identities):
                return None
    if record.validation_status != OutcomeValidationStatus.OUTCOME_VALIDATED:
        return None

    input_fp = compute_input_fingerprint(record.sanitized_inputs)
    prev = repo.get_latest_comparable(
        workflow_id=record.workflow_id,
        workflow_version=record.workflow_version,
        input_fingerprint=input_fp,
    )

    valid_outputs = [out for out in record.extracted_outputs if out.valid]
    snapshot = ResultSnapshot(
        id=f"snap_{uuid4().hex[:12]}",
        workflow_id=record.workflow_id,
        workflow_version=record.workflow_version,
        execution_id=record.execution_id,
        input_fingerprint=input_fp,
        sanitized_inputs=dict(record.sanitized_inputs),
        created_at=datetime.now(timezone.utc),
        output_schema_version="1.1.0",
        outputs=valid_outputs,
        sources=list(record.sources_checked),
        complete=True,
    )
    created = repo.create(snapshot, retention_limit=monitoring.snapshot_retention_limit)
    return created, (prev.id if prev is not None else None)
