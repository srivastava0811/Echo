"""Workflow repository abstraction and SQLite implementation with approval hashing."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

from app.core.exceptions import AppError
from app.services.workflow_compiler import rechain
from app.services.workflow_validation_service import validate_workflow_payload
from app.schemas.variable import VariableType, WorkflowInputVariable
from app.schemas.workflow import (
    WorkflowDefinition,
    WorkflowPatchRequest,
    WorkflowRecord,
    WorkflowStatus,
    WorkflowSummary,
    WorkflowValidationResult,
)


def compute_workflow_approval_hash(definition: WorkflowDefinition) -> str:
    """Compute a deterministic SHA-256 hash over execution-relevant workflow fields."""
    canonical_payload = {
        "schema_version": definition.schema_version,
        "id": definition.id,
        "version": definition.version,
        "entry_step": definition.entry_step,
        "inputs": [v.model_dump(mode="json") for v in definition.inputs],
        "outputs": [o.model_dump(mode="json") for o in definition.outputs],
        "permissions": definition.permissions.model_dump(mode="json"),
        "settings": definition.settings.model_dump(mode="json"),
        "recovery_policy": definition.recovery_policy.model_dump(mode="json"),
        "reporting": definition.reporting.model_dump(mode="json"),
        "monitoring": definition.monitoring.model_dump(mode="json"),
        "trigger_preferences": definition.trigger_preferences.model_dump(mode="json"),
        "steps": [s.model_dump(mode="json") for s in definition.steps],
    }
    encoded = json.dumps(canonical_payload, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return hashlib.sha256(encoded).hexdigest()


class WorkflowRepository(ABC):
    """Persistence contract for Echo workflows."""

    @abstractmethod
    def initialize(self) -> None:
        """Create tables/indexes if missing."""

    @abstractmethod
    def create(self, record: WorkflowRecord) -> WorkflowRecord:
        """Persist a new workflow draft."""

    @abstractmethod
    def get_by_id(self, workflow_id: str) -> WorkflowRecord | None:
        """Retrieve full workflow record by ID."""

    @abstractmethod
    def list_summaries(self) -> list[WorkflowSummary]:
        """List workflows ordered by updated_at descending."""

    @abstractmethod
    def update(self, workflow_id: str, patch: WorkflowPatchRequest) -> WorkflowRecord:
        """Apply permitted edits and invalidate prior approval if execution-affecting."""

    @abstractmethod
    def approve(self, workflow_id: str) -> WorkflowRecord:
        """Approve the current validated workflow version and record its approval hash."""

    @abstractmethod
    def reject(self, workflow_id: str) -> WorkflowRecord:
        """Mark workflow as rejected and clear approval."""

    @abstractmethod
    def duplicate(self, workflow_id: str, new_name: str | None = None) -> WorkflowRecord:
        """Clone an existing workflow into a fresh draft."""

    @abstractmethod
    def delete_by_id(self, workflow_id: str) -> bool:
        """Delete workflow by ID."""

    @abstractmethod
    def count(self) -> int:
        """Count total stored workflows."""


class SQLiteWorkflowRepository(WorkflowRepository):
    """Local SQLite persistence for workflows, approvals, and execution provenance."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        return conn

    def initialize(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS workflows (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    source_recording_id TEXT,
                    generation_run_id TEXT,
                    definition_json TEXT NOT NULL,
                    validation_json TEXT NOT NULL,
                    interpretation_json TEXT,
                    proposed_actions_count INTEGER NOT NULL DEFAULT 0,
                    approval_hash TEXT,
                    approved_version INTEGER,
                    approved_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_workflows_updated_at
                ON workflows (updated_at DESC);
                """
            )
            conn.commit()

        # Hash/schema hardening requires explicit reapproval of incompatible saved behavior.
        with self._connect() as conn:
            approved_rows = conn.execute("SELECT * FROM workflows WHERE approval_hash IS NOT NULL").fetchall()
        for row in approved_rows:
            record = self._row_to_record(row)
            validation = validate_workflow_payload(record.definition.model_dump(mode="json"))
            if record.approval_hash != compute_workflow_approval_hash(record.definition) or not validation.valid:
                record.status = WorkflowStatus.DRAFT
                record.definition.status = WorkflowStatus.DRAFT
                record.validation_result = validation
                record.approval_hash = None
                record.approved_at = None
                record.approved_version = None
                self._save_record(record)

    def create(self, record: WorkflowRecord) -> WorkflowRecord:
        with self._connect() as conn:
            try:
                conn.execute(
                    """
                    INSERT INTO workflows (
                        id, name, description, version, status,
                        source_recording_id, generation_run_id,
                        definition_json, validation_json, interpretation_json,
                        proposed_actions_count, approval_hash, approved_version,
                        approved_at, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        record.id,
                        record.name,
                        record.description,
                        record.version,
                        record.status.value,
                        record.source_recording_id,
                        record.generation_run_id,
                        record.definition.model_dump_json(),
                        record.validation_result.model_dump_json(),
                        json.dumps(record.interpretation_json)
                        if record.interpretation_json is not None
                        else None,
                        record.proposed_actions_count,
                        record.approval_hash,
                        record.approved_version,
                        record.approved_at.isoformat() if record.approved_at else None,
                        record.created_at.isoformat(),
                        record.updated_at.isoformat(),
                    ),
                )
                conn.commit()
            except sqlite3.IntegrityError as exc:
                raise AppError(
                    code="WORKFLOW_ALREADY_EXISTS",
                    message=f"Workflow '{record.id}' already exists.",
                    status_code=409,
                ) from exc
        return record

    def _row_to_record(self, row: sqlite3.Row) -> WorkflowRecord:
        definition = WorkflowDefinition.model_validate_json(row["definition_json"])
        validation = WorkflowValidationResult.model_validate_json(row["validation_json"])
        interp = (
            json.loads(row["interpretation_json"])
            if row["interpretation_json"]
            else None
        )
        return WorkflowRecord(
            id=row["id"],
            name=row["name"],
            description=row["description"],
            version=row["version"],
            status=WorkflowStatus(row["status"]),
            source_recording_id=row["source_recording_id"],
            generation_run_id=row["generation_run_id"],
            definition=definition,
            validation_result=validation,
            interpretation_json=interp,
            proposed_actions_count=row["proposed_actions_count"],
            approval_hash=row["approval_hash"],
            approved_version=row["approved_version"],
            approved_at=datetime.fromisoformat(row["approved_at"])
            if row["approved_at"]
            else None,
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def get_by_id(self, workflow_id: str) -> WorkflowRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM workflows WHERE id = ?;",
                (workflow_id,),
            ).fetchone()
        return self._row_to_record(row) if row is not None else None

    def list_summaries(self) -> list[WorkflowSummary]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM workflows ORDER BY updated_at DESC;"
            ).fetchall()

            summaries: list[WorkflowSummary] = []
            # Check if executions table exists to enrich last execution status safely
            has_exec_table = (
                conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name='executions';"
                ).fetchone()
                is not None
            )

            for row in rows:
                record = self._row_to_record(row)
                last_status: str | None = None
                last_exec_id: str | None = None
                if has_exec_table:
                    exec_row = conn.execute(
                        """
                        SELECT execution_id, status
                        FROM executions
                        WHERE workflow_id = ?
                        ORDER BY started_at DESC
                        LIMIT 1;
                        """,
                        (record.id,),
                    ).fetchone()
                    if exec_row is not None:
                        last_exec_id = exec_row["execution_id"]
                        last_status = exec_row["status"]

                summaries.append(
                    WorkflowSummary(
                        id=record.id,
                        name=record.name,
                        description=record.description,
                        status=record.status,
                        version=record.version,
                        step_count=len(record.definition.steps),
                        input_count=len(record.definition.inputs),
                        output_count=len(record.definition.outputs),
                        source_recording_id=record.source_recording_id,
                        created_at=record.created_at,
                        updated_at=record.updated_at,
                        approved_version=record.approved_version,
                        last_execution_status=last_status,
                        last_execution_id=last_exec_id,
                    )
                )
        return summaries

    def _save_record(self, record: WorkflowRecord) -> WorkflowRecord:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE workflows
                SET name = ?, description = ?, version = ?, status = ?,
                    definition_json = ?, validation_json = ?,
                    approval_hash = ?, approved_version = ?, approved_at = ?,
                    updated_at = ?
                WHERE id = ?;
                """,
                (
                    record.name,
                    record.description,
                    record.version,
                    record.status.value,
                    record.definition.model_dump_json(),
                    record.validation_result.model_dump_json(),
                    record.approval_hash,
                    record.approved_version,
                    record.approved_at.isoformat() if record.approved_at else None,
                    record.updated_at.isoformat(),
                    record.id,
                ),
            )
            conn.commit()
        return record

    def update(self, workflow_id: str, patch: WorkflowPatchRequest) -> WorkflowRecord:
        existing = self.get_by_id(workflow_id)
        if existing is None:
            raise AppError(
                code="WORKFLOW_NOT_FOUND",
                message=f"Workflow '{workflow_id}' was not found.",
                status_code=404,
            )

        now = datetime.now(timezone.utc)
        defn = existing.definition.model_copy(deep=True)
        execution_affecting = False

        if patch.name is not None:
            defn.name = patch.name
        if patch.description is not None:
            defn.description = patch.description

        if patch.inputs is not None:
            defn.inputs = patch.inputs
            execution_affecting = True
        if patch.steps is not None:
            original_steps = {step.id: step for step in existing.definition.steps}
            defn.steps = patch.steps
            if not defn.steps:
                raise AppError(code="WORKFLOW_INVALID", message="Keep at least one step.", status_code=422)
            rechain(defn.steps)
            defn.entry_step = defn.steps[0].id
            defn.permissions.approved_extraction_selectors = [s.parameters.collection_selector for s in defn.steps
                if s.type.value == "extract" and s.parameters.collection_selector]
            for step in defn.steps:
                old = original_steps.get(step.id)
                if step.type.value == "extract" and (old is None or old.parameters.collection_selector != step.parameters.collection_selector):
                    step.parameters.collection_evidence = "proposed"
                    step.parameters.collection_alternatives = []
                    for spec in step.parameters.field_specs.values():
                        spec.evidence = "proposed"
                        spec.selector_alternatives = []
                for name, spec in step.parameters.field_specs.items():
                    if old is None or (old.parameters.fields or {}).get(name) != (step.parameters.fields or {}).get(name):
                        spec.evidence = "proposed"
                        spec.selector_alternatives = []
            execution_affecting = True
        if patch.outputs is not None:
            defn.outputs = patch.outputs
            execution_affecting = True
        if patch.settings is not None:
            defn.settings = patch.settings
            execution_affecting = True

        # Optional promotion of a step's literal fill/select value into a workflow input variable
        if patch.promote_constant_step_id and patch.promote_variable_id:
            var_id = patch.promote_variable_id.strip()
            var_name = (patch.promote_variable_name or var_id.replace("_", " ").title()).strip()
            promoted_default: str | None = None
            for step in defn.steps:
                if step.id == patch.promote_constant_step_id:
                    if step.parameters.value is not None and "{{" not in step.parameters.value:
                        promoted_default = step.parameters.value
                        step.parameters.value = f"{{{{inputs.{var_id}}}}}"
                    elif (
                        step.parameters.option_value is not None
                        and "{{" not in step.parameters.option_value
                    ):
                        promoted_default = step.parameters.option_value
                        step.parameters.option_value = f"{{{{inputs.{var_id}}}}}"
            if promoted_default is None:
                raise AppError(
                    code="PROMOTE_CONSTANT_FAILED",
                    message=f"Step '{patch.promote_constant_step_id}' has no literal constant value to parameterize.",
                    status_code=422,
                )
            if not any(v.id == var_id for v in defn.inputs):
                defn.inputs.append(
                    WorkflowInputVariable(
                        id=var_id,
                        name=var_name,
                        type=VariableType.STRING,
                        required=True,
                        default=promoted_default,
                        original_value=promoted_default,
                        source_event_ids=[],
                        detection_reason="Converted from constant to reusable input by user.",
                    )
                )
            execution_affecting = True

        if execution_affecting:
            defn.version = existing.version + 1
            defn.status = WorkflowStatus.DRAFT
        defn.updated_at = now

        # Re-validate the full authoritative WorkflowDefinition
        validation = validate_workflow_payload(defn.model_dump(mode="json"))
        # Schema errors cannot be persisted; logical errors remain editable drafts.
        try:
            validated_defn = WorkflowDefinition.model_validate(defn.model_dump(mode="python"))
        except ValueError as exc:
            raise AppError(code="WORKFLOW_INVALID", message="; ".join(validation.errors), status_code=422) from exc

        updated_record = existing.model_copy(
            update={
                "name": validated_defn.name,
                "description": validated_defn.description,
                "version": validated_defn.version,
                "status": WorkflowStatus.DRAFT if execution_affecting else existing.status,
                "definition": validated_defn,
                "validation_result": validation,
                "approval_hash": None if execution_affecting else existing.approval_hash,
                "approved_version": None if execution_affecting else existing.approved_version,
                "approved_at": None if execution_affecting else existing.approved_at,
                "updated_at": now,
            }
        )
        return self._save_record(updated_record)

    def approve(self, workflow_id: str) -> WorkflowRecord:
        existing = self.get_by_id(workflow_id)
        if existing is None:
            raise AppError(
                code="WORKFLOW_NOT_FOUND",
                message=f"Workflow '{workflow_id}' was not found.",
                status_code=404,
            )
        existing.validation_result = validate_workflow_payload(existing.definition.model_dump(mode="json"))
        if not existing.validation_result.valid:
            raise AppError(
                code="WORKFLOW_INVALID",
                message="Invalid workflows cannot be approved for execution.",
                status_code=422,
            )

        now = datetime.now(timezone.utc)
        defn = existing.definition.model_copy(
            update={"status": WorkflowStatus.APPROVED, "updated_at": now}
        )
        approval_hash = compute_workflow_approval_hash(defn)
        approved = existing.model_copy(
            update={
                "status": WorkflowStatus.APPROVED,
                "definition": defn,
                "approval_hash": approval_hash,
                "approved_version": existing.version,
                "approved_at": now,
                "updated_at": now,
            }
        )
        return self._save_record(approved)

    def reject(self, workflow_id: str) -> WorkflowRecord:
        existing = self.get_by_id(workflow_id)
        if existing is None:
            raise AppError(
                code="WORKFLOW_NOT_FOUND",
                message=f"Workflow '{workflow_id}' was not found.",
                status_code=404,
            )
        now = datetime.now(timezone.utc)
        defn = existing.definition.model_copy(
            update={"status": WorkflowStatus.REJECTED, "updated_at": now}
        )
        rejected = existing.model_copy(
            update={
                "status": WorkflowStatus.REJECTED,
                "definition": defn,
                "approval_hash": None,
                "approved_version": None,
                "approved_at": None,
                "updated_at": now,
            }
        )
        return self._save_record(rejected)

    def duplicate(self, workflow_id: str, new_name: str | None = None) -> WorkflowRecord:
        existing = self.get_by_id(workflow_id)
        if existing is None:
            raise AppError(
                code="WORKFLOW_NOT_FOUND",
                message=f"Workflow '{workflow_id}' was not found.",
                status_code=404,
            )
        now = datetime.now(timezone.utc)
        new_id = f"wf_{uuid4().hex[:12]}"
        cloned_name = (new_name or f"{existing.name} (Copy)")[:160]
        cloned_defn = existing.definition.model_copy(
            deep=True,
            update={
                "id": new_id,
                "name": cloned_name,
                "version": 1,
                "status": WorkflowStatus.DRAFT,
                "created_at": now,
                "updated_at": now,
            },
        )
        clone = WorkflowRecord(
            id=new_id,
            name=cloned_name,
            description=existing.description,
            version=1,
            status=WorkflowStatus.DRAFT,
            source_recording_id=existing.source_recording_id,
            generation_run_id=existing.generation_run_id,
            definition=cloned_defn,
            validation_result=existing.validation_result.model_copy(
                update={"workflow_id": new_id}
            ),
            interpretation_json=existing.interpretation_json,
            proposed_actions_count=existing.proposed_actions_count,
            approval_hash=None,
            approved_version=None,
            approved_at=None,
            created_at=now,
            updated_at=now,
        )
        return self.create(clone)

    def delete_by_id(self, workflow_id: str) -> bool:
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM workflows WHERE id = ?;", (workflow_id,))
            conn.commit()
            return cursor.rowcount > 0

    def count(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS total FROM workflows;").fetchone()
            return int(row["total"]) if row is not None else 0
