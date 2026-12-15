"""SQLite repositories for generation runs, executions, snapshots, and run events."""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import sqlite3

from app.schemas.events import (
    ExecutionEvent,
    GenerationRunRecord,
    GenerationRunStatus,
    RunEventType,
)
from app.schemas.execution import (
    ExecutionMode,
    ExecutionRecord,
    ExecutionStatus,
    ExecutionSummaryItem,
    ExecutionSummaryReport,
    ExtractedOutput,
    OutcomeValidationStatus,
    StepExecutionResult,
    TriggerType,
)
from app.schemas.future_contracts import ResultSnapshot


class _SQLiteMixin:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        return conn


class SQLiteGenerationRepository(_SQLiteMixin):
    """Persists recording-to-workflow generation runs."""

    def initialize(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS generation_runs (
                    id TEXT PRIMARY KEY,
                    recording_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    workflow_id TEXT,
                    interpreter_summary_json TEXT,
                    model_calls INTEGER NOT NULL DEFAULT 0,
                    total_input_tokens INTEGER NOT NULL DEFAULT 0,
                    total_output_tokens INTEGER NOT NULL DEFAULT 0,
                    estimated_cost_usd REAL NOT NULL DEFAULT 0.0,
                    started_at TEXT NOT NULL,
                    completed_at TEXT,
                    duration_ms INTEGER NOT NULL DEFAULT 0,
                    error_message TEXT
                );
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_generation_recording
                ON generation_runs (recording_id, started_at DESC);
                """
            )
            conn.commit()

    def create(self, run: GenerationRunRecord) -> GenerationRunRecord:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO generation_runs (
                    id, recording_id, status, workflow_id, interpreter_summary_json,
                    model_calls, total_input_tokens, total_output_tokens,
                    estimated_cost_usd, started_at, completed_at, duration_ms, error_message
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    run.id,
                    run.recording_id,
                    run.status.value,
                    run.workflow_id,
                    json.dumps(run.interpreter_summary)
                    if run.interpreter_summary is not None
                    else None,
                    run.model_calls,
                    run.total_input_tokens,
                    run.total_output_tokens,
                    run.estimated_cost_usd,
                    run.started_at.isoformat(),
                    run.completed_at.isoformat() if run.completed_at else None,
                    run.duration_ms,
                    run.error_message,
                ),
            )
            conn.commit()
        return run

    def update(self, run: GenerationRunRecord) -> GenerationRunRecord:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE generation_runs
                SET status = ?, workflow_id = ?, interpreter_summary_json = ?,
                    model_calls = ?, total_input_tokens = ?, total_output_tokens = ?,
                    estimated_cost_usd = ?, completed_at = ?, duration_ms = ?, error_message = ?
                WHERE id = ?;
                """,
                (
                    run.status.value,
                    run.workflow_id,
                    json.dumps(run.interpreter_summary)
                    if run.interpreter_summary is not None
                    else None,
                    run.model_calls,
                    run.total_input_tokens,
                    run.total_output_tokens,
                    run.estimated_cost_usd,
                    run.completed_at.isoformat() if run.completed_at else None,
                    run.duration_ms,
                    run.error_message,
                    run.id,
                ),
            )
            conn.commit()
        return run

    def get_by_id(self, generation_id: str) -> GenerationRunRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM generation_runs WHERE id = ?;",
                (generation_id,),
            ).fetchone()
        if row is None:
            return None
        return GenerationRunRecord(
            id=row["id"],
            recording_id=row["recording_id"],
            status=GenerationRunStatus(row["status"]),
            workflow_id=row["workflow_id"],
            interpreter_summary=json.loads(row["interpreter_summary_json"])
            if row["interpreter_summary_json"]
            else None,
            model_calls=row["model_calls"],
            total_input_tokens=row["total_input_tokens"],
            total_output_tokens=row["total_output_tokens"],
            estimated_cost_usd=row["estimated_cost_usd"],
            started_at=datetime.fromisoformat(row["started_at"]),
            completed_at=datetime.fromisoformat(row["completed_at"])
            if row["completed_at"]
            else None,
            duration_ms=row["duration_ms"],
            error_message=row["error_message"],
        )

    def find_active_by_recording(self, recording_id: str) -> GenerationRunRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT id FROM generation_runs
                WHERE recording_id = ? AND status IN ('pending', 'running')
                ORDER BY started_at DESC
                LIMIT 1;
                """,
                (recording_id,),
            ).fetchone()
        return self.get_by_id(row["id"]) if row is not None else None


class SQLiteExecutionRepository(_SQLiteMixin):
    """Persists workflow executions, step results, extracted outputs, and summaries."""

    def initialize(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS executions (
                    execution_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    workflow_id TEXT NOT NULL,
                    workflow_name TEXT NOT NULL,
                    workflow_version INTEGER NOT NULL,
                    trigger_type TEXT NOT NULL,
                    trigger_id TEXT,
                    sanitized_inputs_json TEXT NOT NULL,
                    execution_mode TEXT NOT NULL,
                    status TEXT NOT NULL,
                    validation_status TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    completed_at TEXT,
                    duration_ms INTEGER NOT NULL DEFAULT 0,
                    current_step_id TEXT,
                    completed_step_count INTEGER NOT NULL DEFAULT 0,
                    total_steps INTEGER NOT NULL DEFAULT 0,
                    failed_step_id TEXT,
                    step_results_json TEXT NOT NULL,
                    extracted_outputs_json TEXT NOT NULL,
                    sources_checked_json TEXT NOT NULL,
                    snapshot_id TEXT,
                    summary_json TEXT,
                    error_summary TEXT
                );
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_executions_started_at
                ON executions (started_at DESC);
                """
            )
            conn.commit()

    def create(self, record: ExecutionRecord) -> ExecutionRecord:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO executions (
                    execution_id, run_id, workflow_id, workflow_name, workflow_version,
                    trigger_type, trigger_id, sanitized_inputs_json, execution_mode,
                    status, validation_status, started_at, completed_at, duration_ms,
                    current_step_id, completed_step_count, total_steps, failed_step_id,
                    step_results_json, extracted_outputs_json, sources_checked_json,
                    snapshot_id, summary_json, error_summary
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    record.execution_id,
                    record.run_id,
                    record.workflow_id,
                    record.workflow_name,
                    record.workflow_version,
                    record.trigger_type.value,
                    record.trigger_id,
                    json.dumps(record.sanitized_inputs),
                    record.execution_mode.value,
                    record.status.value,
                    record.validation_status.value,
                    record.started_at.isoformat(),
                    record.completed_at.isoformat() if record.completed_at else None,
                    record.duration_ms,
                    record.current_step_id,
                    record.completed_step_count,
                    record.total_steps,
                    record.failed_step_id,
                    json.dumps([s.model_dump(mode="json") for s in record.step_results]),
                    json.dumps(
                        [o.model_dump(mode="json") for o in record.extracted_outputs]
                    ),
                    json.dumps(record.sources_checked),
                    record.snapshot_id,
                    record.summary.model_dump_json() if record.summary else None,
                    record.error_summary,
                ),
            )
            conn.commit()
        return record

    def update(self, record: ExecutionRecord) -> ExecutionRecord:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE executions
                SET status = ?, validation_status = ?, completed_at = ?, duration_ms = ?,
                    current_step_id = ?, completed_step_count = ?, failed_step_id = ?,
                    step_results_json = ?, extracted_outputs_json = ?, sources_checked_json = ?,
                    snapshot_id = ?, summary_json = ?, error_summary = ?
                WHERE execution_id = ?;
                """,
                (
                    record.status.value,
                    record.validation_status.value,
                    record.completed_at.isoformat() if record.completed_at else None,
                    record.duration_ms,
                    record.current_step_id,
                    record.completed_step_count,
                    record.failed_step_id,
                    json.dumps([s.model_dump(mode="json") for s in record.step_results]),
                    json.dumps(
                        [o.model_dump(mode="json") for o in record.extracted_outputs]
                    ),
                    json.dumps(record.sources_checked),
                    record.snapshot_id,
                    record.summary.model_dump_json() if record.summary else None,
                    record.error_summary,
                    record.execution_id,
                ),
            )
            conn.commit()
        return record

    def _row_to_record(self, row: sqlite3.Row) -> ExecutionRecord:
        return ExecutionRecord(
            execution_id=row["execution_id"],
            run_id=row["run_id"],
            workflow_id=row["workflow_id"],
            workflow_name=row["workflow_name"],
            workflow_version=row["workflow_version"],
            trigger_type=TriggerType(row["trigger_type"]),
            trigger_id=row["trigger_id"],
            sanitized_inputs=json.loads(row["sanitized_inputs_json"]),
            execution_mode=ExecutionMode(row["execution_mode"]),
            status=ExecutionStatus(row["status"]),
            validation_status=OutcomeValidationStatus(row["validation_status"]),
            started_at=datetime.fromisoformat(row["started_at"]),
            completed_at=datetime.fromisoformat(row["completed_at"])
            if row["completed_at"]
            else None,
            duration_ms=row["duration_ms"],
            current_step_id=row["current_step_id"],
            completed_step_count=row["completed_step_count"],
            total_steps=row["total_steps"],
            failed_step_id=row["failed_step_id"],
            step_results=[
                StepExecutionResult.model_validate(item)
                for item in json.loads(row["step_results_json"])
            ],
            extracted_outputs=[
                ExtractedOutput.model_validate(item)
                for item in json.loads(row["extracted_outputs_json"])
            ],
            sources_checked=json.loads(row["sources_checked_json"]),
            snapshot_id=row["snapshot_id"],
            summary=ExecutionSummaryReport.model_validate_json(row["summary_json"])
            if row["summary_json"]
            else None,
            error_summary=row["error_summary"],
        )

    def get_by_id(self, execution_id: str) -> ExecutionRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM executions WHERE execution_id = ?;",
                (execution_id,),
            ).fetchone()
        return self._row_to_record(row) if row is not None else None

    def list_summaries(self, workflow_id: str | None = None) -> list[ExecutionSummaryItem]:
        with self._connect() as conn:
            if workflow_id:
                rows = conn.execute(
                    "SELECT * FROM executions WHERE workflow_id = ? ORDER BY started_at DESC;",
                    (workflow_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM executions ORDER BY started_at DESC;"
                ).fetchall()

        items: list[ExecutionSummaryItem] = []
        for row in rows:
            outputs = json.loads(row["extracted_outputs_json"])
            items.append(
                ExecutionSummaryItem(
                    execution_id=row["execution_id"],
                    run_id=row["run_id"],
                    workflow_id=row["workflow_id"],
                    workflow_name=row["workflow_name"],
                    workflow_version=row["workflow_version"],
                    trigger_type=TriggerType(row["trigger_type"]),
                    execution_mode=ExecutionMode(row["execution_mode"]),
                    status=ExecutionStatus(row["status"]),
                    started_at=datetime.fromisoformat(row["started_at"]),
                    completed_at=datetime.fromisoformat(row["completed_at"])
                    if row["completed_at"]
                    else None,
                    duration_ms=row["duration_ms"],
                    completed_step_count=row["completed_step_count"],
                    total_steps=row["total_steps"],
                    output_count=len(outputs),
                    snapshot_id=row["snapshot_id"],
                )
            )
        return items

    def list_by_monitor(self, monitor_id: str, *, limit: int = 50) -> list[ExecutionSummaryItem]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM executions WHERE trigger_id = ? ORDER BY started_at DESC LIMIT ?;",
                (monitor_id, limit),
            ).fetchall()

        items: list[ExecutionSummaryItem] = []
        for row in rows:
            outputs = json.loads(row["extracted_outputs_json"])
            items.append(
                ExecutionSummaryItem(
                    execution_id=row["execution_id"],
                    run_id=row["run_id"],
                    workflow_id=row["workflow_id"],
                    workflow_name=row["workflow_name"],
                    workflow_version=row["workflow_version"],
                    trigger_type=TriggerType(row["trigger_type"]),
                    execution_mode=ExecutionMode(row["execution_mode"]),
                    status=ExecutionStatus(row["status"]),
                    started_at=datetime.fromisoformat(row["started_at"]),
                    completed_at=datetime.fromisoformat(row["completed_at"])
                    if row["completed_at"]
                    else None,
                    duration_ms=row["duration_ms"],
                    completed_step_count=row["completed_step_count"],
                    total_steps=row["total_steps"],
                    output_count=len(outputs),
                    snapshot_id=row["snapshot_id"],
                )
            )
        return items

    def count_active(self) -> int:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS total FROM executions WHERE status IN ('pending', 'queued', 'running');"
            ).fetchone()
            return int(row["total"]) if row is not None else 0


class SQLiteSnapshotRepository(_SQLiteMixin):
    """Persists comparable validated execution snapshots for future change detection."""

    def initialize(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS snapshots (
                    id TEXT PRIMARY KEY,
                    workflow_id TEXT NOT NULL,
                    workflow_version INTEGER NOT NULL,
                    execution_id TEXT NOT NULL,
                    input_fingerprint TEXT NOT NULL,
                    sanitized_inputs_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    output_schema_version TEXT NOT NULL,
                    outputs_json TEXT NOT NULL,
                    sources_json TEXT NOT NULL,
                    complete INTEGER NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_snapshots_comparable
                ON snapshots (workflow_id, workflow_version, input_fingerprint, created_at DESC);
                """
            )
            conn.commit()

    def create(self, snapshot: ResultSnapshot, retention_limit: int = 25) -> ResultSnapshot:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO snapshots (
                    id, workflow_id, workflow_version, execution_id, input_fingerprint,
                    sanitized_inputs_json, created_at, output_schema_version,
                    outputs_json, sources_json, complete
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    snapshot.id,
                    snapshot.workflow_id,
                    snapshot.workflow_version,
                    snapshot.execution_id,
                    snapshot.input_fingerprint,
                    json.dumps(snapshot.sanitized_inputs),
                    snapshot.created_at.isoformat(),
                    snapshot.output_schema_version,
                    json.dumps([o.model_dump(mode="json") for o in snapshot.outputs]),
                    json.dumps(snapshot.sources),
                    1 if snapshot.complete else 0,
                ),
            )
            # Enforce bounded snapshot retention per comparable key
            conn.execute(
                """
                DELETE FROM snapshots
                WHERE id IN (
                    SELECT id FROM snapshots
                    WHERE workflow_id = ? AND workflow_version = ? AND input_fingerprint = ?
                    ORDER BY created_at DESC
                    LIMIT -1 OFFSET ?
                );
                """,
                (
                    snapshot.workflow_id,
                    snapshot.workflow_version,
                    snapshot.input_fingerprint,
                    retention_limit,
                ),
            )
            conn.commit()
        return snapshot

    def get_by_id(self, snapshot_id: str) -> ResultSnapshot | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM snapshots WHERE id = ?;",
                (snapshot_id,),
            ).fetchone()
        if row is None:
            return None
        return ResultSnapshot(
            id=row["id"],
            workflow_id=row["workflow_id"],
            workflow_version=row["workflow_version"],
            execution_id=row["execution_id"],
            input_fingerprint=row["input_fingerprint"],
            sanitized_inputs=json.loads(row["sanitized_inputs_json"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            output_schema_version=row["output_schema_version"],
            outputs=[
                ExtractedOutput.model_validate(item)
                for item in json.loads(row["outputs_json"])
            ],
            sources=json.loads(row["sources_json"]),
            complete=bool(row["complete"]),
        )

    def get_latest_comparable(
        self,
        workflow_id: str,
        workflow_version: int,
        input_fingerprint: str,
        *,
        exclude_snapshot_id: str | None = None,
        before_snapshot_id: str | None = None,
    ) -> ResultSnapshot | None:
        with self._connect() as conn:
            if before_snapshot_id:
                row = conn.execute(
                    """
                    SELECT s.id FROM snapshots s JOIN snapshots anchor ON anchor.id = ?
                    WHERE s.workflow_id = ? AND s.workflow_version = ?
                      AND s.input_fingerprint = ? AND s.complete = 1
                      AND (s.created_at < anchor.created_at OR
                           (s.created_at = anchor.created_at AND s.rowid < anchor.rowid))
                    ORDER BY s.created_at DESC, s.rowid DESC LIMIT 1;
                    """,
                    (before_snapshot_id, workflow_id, workflow_version, input_fingerprint),
                ).fetchone()
            elif exclude_snapshot_id:
                row = conn.execute(
                    """
                    SELECT id FROM snapshots
                    WHERE workflow_id = ? AND workflow_version = ?
                      AND input_fingerprint = ? AND complete = 1 AND id != ?
                    ORDER BY created_at DESC
                    LIMIT 1;
                    """,
                    (workflow_id, workflow_version, input_fingerprint, exclude_snapshot_id),
                ).fetchone()
            else:
                row = conn.execute(
                    """
                    SELECT id FROM snapshots
                    WHERE workflow_id = ? AND workflow_version = ?
                      AND input_fingerprint = ? AND complete = 1
                    ORDER BY created_at DESC
                    LIMIT 1;
                    """,
                    (workflow_id, workflow_version, input_fingerprint),
                ).fetchone()
        return self.get_by_id(row["id"]) if row is not None else None

    def get_by_execution_id(self, execution_id: str) -> ResultSnapshot | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id FROM snapshots WHERE execution_id = ? LIMIT 1;",
                (execution_id,),
            ).fetchone()
        return self.get_by_id(row["id"]) if row is not None else None


class SQLiteRunEventRepository(_SQLiteMixin):
    """Persists ordered execution & generation events per run_id for SSE replay."""

    def initialize(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS run_events (
                    id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    sequence_number INTEGER NOT NULL,
                    event_type TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    node_id TEXT NOT NULL,
                    parent_node_id TEXT,
                    status TEXT NOT NULL,
                    message TEXT NOT NULL,
                    duration_ms INTEGER,
                    metadata_json TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_run_events_seq
                ON run_events (run_id, sequence_number);
                """
            )
            conn.commit()

    def append_event(self, event: ExecutionEvent) -> ExecutionEvent:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COALESCE(MAX(sequence_number), 0) AS max_seq FROM run_events WHERE run_id = ?;",
                (event.run_id,),
            ).fetchone()
            next_seq = int(row["max_seq"]) + 1 if row else 1
            persisted = event.model_copy(update={"sequence_number": next_seq})
            conn.execute(
                """
                INSERT INTO run_events (
                    id, run_id, sequence_number, event_type, timestamp,
                    node_id, parent_node_id, status, message, duration_ms, metadata_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    persisted.id,
                    persisted.run_id,
                    persisted.sequence_number,
                    persisted.event_type.value,
                    persisted.timestamp.isoformat(),
                    persisted.node_id,
                    persisted.parent_node_id,
                    persisted.status,
                    persisted.message,
                    persisted.duration_ms,
                    json.dumps(persisted.metadata),
                ),
            )
            conn.commit()
        return persisted

    def list_for_run(self, run_id: str, after_sequence: int = 0) -> list[ExecutionEvent]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM run_events
                WHERE run_id = ? AND sequence_number > ?
                ORDER BY sequence_number ASC;
                """,
                (run_id, after_sequence),
            ).fetchall()

        return [
            ExecutionEvent(
                id=row["id"],
                run_id=row["run_id"],
                sequence_number=row["sequence_number"],
                event_type=RunEventType(row["event_type"]),
                timestamp=datetime.fromisoformat(row["timestamp"]),
                node_id=row["node_id"],
                parent_node_id=row["parent_node_id"],
                status=row["status"],
                message=row["message"],
                duration_ms=row["duration_ms"],
                metadata=json.loads(row["metadata_json"]),
            )
            for row in rows
        ]
