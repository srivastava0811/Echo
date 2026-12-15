"""SQLite repositories for Phase 3 recovery attempts, verified repairs, and reports."""

from __future__ import annotations

from datetime import datetime
import json

from app.database.execution_repository import _SQLiteMixin
from app.schemas.recovery import (
    FailureClass,
    RecoveryAttemptRecord,
    RecoveryTier,
    VerifiedRepairRecord,
)
from app.schemas.report import (
    ExecutionReport,
    ReportFinding,
    ReportingStatus,
    SnapshotComparisonResult,
)


class SQLiteRecoveryRepository(_SQLiteMixin):
    """Persists recovery attempts and auditable verified element repairs."""

    def initialize(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS recovery_attempts (
                    id TEXT PRIMARY KEY,
                    execution_id TEXT NOT NULL,
                    workflow_id TEXT NOT NULL,
                    workflow_version INTEGER NOT NULL,
                    step_id TEXT NOT NULL,
                    step_name TEXT,
                    failure_class TEXT NOT NULL,
                    tier TEXT NOT NULL,
                    status TEXT NOT NULL,
                    original_selector TEXT,
                    proposed_locator TEXT,
                    candidate_summary TEXT,
                    explanation TEXT NOT NULL,
                    score REAL,
                    requires_approval INTEGER NOT NULL DEFAULT 0,
                    approved_by_user INTEGER,
                    validation_passed INTEGER NOT NULL DEFAULT 0,
                    duration_ms INTEGER NOT NULL DEFAULT 0,
                    model_name TEXT,
                    input_tokens INTEGER,
                    output_tokens INTEGER,
                    created_at TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_recovery_attempts_exec
                ON recovery_attempts (execution_id, created_at ASC);
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS verified_repairs (
                    id TEXT PRIMARY KEY,
                    workflow_id TEXT NOT NULL,
                    workflow_version INTEGER NOT NULL,
                    step_id TEXT NOT NULL,
                    original_selector TEXT,
                    replacement_strategy TEXT NOT NULL,
                    replacement_value TEXT NOT NULL,
                    recovery_tier TEXT NOT NULL,
                    validation_evidence TEXT NOT NULL,
                    approved_by_user INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    last_verified_at TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_verified_repairs_lookup
                ON verified_repairs (workflow_id, workflow_version, step_id, last_verified_at DESC);
                """
            )
            conn.commit()

    def create_attempt(self, attempt: RecoveryAttemptRecord) -> RecoveryAttemptRecord:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO recovery_attempts (
                    id, execution_id, workflow_id, workflow_version, step_id, step_name,
                    failure_class, tier, status, original_selector, proposed_locator,
                    candidate_summary, explanation, score, requires_approval, approved_by_user,
                    validation_passed, duration_ms, model_name, input_tokens, output_tokens,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    attempt.id,
                    attempt.execution_id,
                    attempt.workflow_id,
                    attempt.workflow_version,
                    attempt.step_id,
                    attempt.step_name,
                    attempt.failure_class.value,
                    attempt.tier.value,
                    attempt.status,
                    attempt.original_selector,
                    attempt.proposed_locator,
                    attempt.candidate_summary,
                    attempt.explanation,
                    attempt.score,
                    1 if attempt.requires_approval else 0,
                    (1 if attempt.approved_by_user else 0)
                    if attempt.approved_by_user is not None
                    else None,
                    1 if attempt.validation_passed else 0,
                    attempt.duration_ms,
                    attempt.model_name,
                    attempt.input_tokens,
                    attempt.output_tokens,
                    attempt.created_at.isoformat(),
                ),
            )
            conn.commit()
        return attempt

    def list_attempts_by_execution(self, execution_id: str) -> list[RecoveryAttemptRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM recovery_attempts
                WHERE execution_id = ?
                ORDER BY created_at ASC;
                """,
                (execution_id,),
            ).fetchall()

        return [
            RecoveryAttemptRecord(
                id=row["id"],
                execution_id=row["execution_id"],
                workflow_id=row["workflow_id"],
                workflow_version=row["workflow_version"],
                step_id=row["step_id"],
                step_name=row["step_name"],
                failure_class=FailureClass(row["failure_class"]),
                tier=RecoveryTier(row["tier"]),
                status=row["status"],
                original_selector=row["original_selector"],
                proposed_locator=row["proposed_locator"],
                candidate_summary=row["candidate_summary"],
                explanation=row["explanation"],
                score=row["score"],
                requires_approval=bool(row["requires_approval"]),
                approved_by_user=(
                    bool(row["approved_by_user"])
                    if row["approved_by_user"] is not None
                    else None
                ),
                validation_passed=bool(row["validation_passed"]),
                duration_ms=row["duration_ms"],
                model_name=row["model_name"],
                input_tokens=row["input_tokens"],
                output_tokens=row["output_tokens"],
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        ]

    def finalize_candidate_attempts(self, execution_id: str, step_id: str, validated: bool) -> None:
        """Candidate availability becomes recovery success only after outcome validation."""
        with self._connect() as conn:
            conn.execute("UPDATE recovery_attempts SET status = ?, validation_passed = ? WHERE execution_id = ? AND step_id = ? AND status = 'candidate_found'",
                ("succeeded" if validated else "failed", int(validated), execution_id, step_id))
            conn.commit()

    def save_verified_repair(self, repair: VerifiedRepairRecord) -> VerifiedRepairRecord:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO verified_repairs (
                    id, workflow_id, workflow_version, step_id, original_selector,
                    replacement_strategy, replacement_value, recovery_tier,
                    validation_evidence, approved_by_user, created_at, last_verified_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    repair.id,
                    repair.workflow_id,
                    repair.workflow_version,
                    repair.step_id,
                    repair.original_selector,
                    repair.replacement_strategy,
                    repair.replacement_value,
                    repair.recovery_tier.value,
                    repair.validation_evidence,
                    1 if repair.approved_by_user else 0,
                    repair.created_at.isoformat(),
                    repair.last_verified_at.isoformat(),
                ),
            )
            conn.commit()
        return repair

    def find_verified_repairs(
        self,
        workflow_id: str,
        workflow_version: int,
        step_id: str,
    ) -> list[VerifiedRepairRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM verified_repairs
                WHERE workflow_id = ? AND workflow_version = ? AND step_id = ?
                ORDER BY last_verified_at DESC
                LIMIT 5;
                """,
                (workflow_id, workflow_version, step_id),
            ).fetchall()

        return [
            VerifiedRepairRecord(
                id=row["id"],
                workflow_id=row["workflow_id"],
                workflow_version=row["workflow_version"],
                step_id=row["step_id"],
                original_selector=row["original_selector"],
                replacement_strategy=row["replacement_strategy"],
                replacement_value=row["replacement_value"],
                recovery_tier=RecoveryTier(row["recovery_tier"]),
                validation_evidence=row["validation_evidence"],
                approved_by_user=bool(row["approved_by_user"]),
                created_at=datetime.fromisoformat(row["created_at"]),
                last_verified_at=datetime.fromisoformat(row["last_verified_at"]),
            )
            for row in rows
        ]

    def touch_verified_repair(self, repair_id: str, verified_at: datetime) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE verified_repairs SET last_verified_at = ? WHERE id = ?;",
                (verified_at.isoformat(), repair_id),
            )
            conn.commit()


class SQLiteReportRepository(_SQLiteMixin):
    """Persists execution reports separately so historical reads avoid re-invoking AI."""

    def initialize(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS execution_reports (
                    id TEXT PRIMARY KEY,
                    execution_id TEXT NOT NULL,
                    workflow_id TEXT NOT NULL,
                    workflow_version INTEGER NOT NULL,
                    schema_version TEXT NOT NULL,
                    status TEXT NOT NULL,
                    generation_mode TEXT NOT NULL,
                    title TEXT NOT NULL,
                    executive_summary TEXT NOT NULL,
                    execution_status TEXT NOT NULL,
                    findings_json TEXT NOT NULL,
                    accomplishments_json TEXT NOT NULL,
                    detected_changes_json TEXT NOT NULL,
                    warnings_json TEXT NOT NULL,
                    incomplete_work_json TEXT NOT NULL,
                    source_references_json TEXT NOT NULL,
                    recommended_next_steps_json TEXT NOT NULL,
                    comparison_json TEXT,
                    recovery_summary TEXT,
                    model_name TEXT,
                    input_tokens INTEGER,
                    output_tokens INTEGER,
                    estimated_cost_usd REAL NOT NULL DEFAULT 0.0,
                    duration_ms INTEGER NOT NULL DEFAULT 0,
                    generated_at TEXT NOT NULL,
                    error_message TEXT
                );
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_reports_exec
                ON execution_reports (execution_id, generated_at DESC);
                """
            )
            conn.commit()

    def save_report(self, report: ExecutionReport) -> ExecutionReport:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO execution_reports (
                    id, execution_id, workflow_id, workflow_version, schema_version,
                    status, generation_mode, title, executive_summary, execution_status,
                    findings_json, accomplishments_json, detected_changes_json,
                    warnings_json, incomplete_work_json, source_references_json,
                    recommended_next_steps_json, comparison_json, recovery_summary,
                    model_name, input_tokens, output_tokens, estimated_cost_usd,
                    duration_ms, generated_at, error_message
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    report.id,
                    report.execution_id,
                    report.workflow_id,
                    report.workflow_version,
                    report.schema_version,
                    report.status.value,
                    report.generation_mode,
                    report.title,
                    report.executive_summary,
                    report.execution_status,
                    json.dumps([f.model_dump(mode="json") for f in report.key_findings]),
                    json.dumps(report.accomplishments),
                    json.dumps(report.detected_changes),
                    json.dumps(report.warnings),
                    json.dumps(report.incomplete_work),
                    json.dumps(report.source_references),
                    json.dumps(report.recommended_next_steps),
                    json.dumps(report.comparison.model_dump(mode="json"))
                    if report.comparison is not None
                    else None,
                    report.recovery_summary,
                    report.model_name,
                    report.input_tokens,
                    report.output_tokens,
                    report.estimated_cost_usd,
                    report.duration_ms,
                    report.generated_at.isoformat(),
                    report.error_message,
                ),
            )
            conn.commit()
        return report

    def get_latest_by_execution(self, execution_id: str) -> ExecutionReport | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM execution_reports
                WHERE execution_id = ?
                ORDER BY generated_at DESC
                LIMIT 1;
                """,
                (execution_id,),
            ).fetchone()
        if row is None:
            return None
        return ExecutionReport(
            id=row["id"],
            execution_id=row["execution_id"],
            workflow_id=row["workflow_id"],
            workflow_version=row["workflow_version"],
            schema_version=row["schema_version"],
            status=ReportingStatus(row["status"]),
            generation_mode=row["generation_mode"],
            title=row["title"],
            executive_summary=row["executive_summary"],
            execution_status=row["execution_status"],
            key_findings=[
                ReportFinding.model_validate(item)
                for item in json.loads(row["findings_json"])
            ],
            accomplishments=json.loads(row["accomplishments_json"]),
            detected_changes=json.loads(row["detected_changes_json"]),
            warnings=json.loads(row["warnings_json"]),
            incomplete_work=json.loads(row["incomplete_work_json"]),
            source_references=json.loads(row["source_references_json"]),
            recommended_next_steps=json.loads(row["recommended_next_steps_json"]),
            comparison=(
                SnapshotComparisonResult.model_validate(json.loads(row["comparison_json"]))
                if row["comparison_json"]
                else None
            ),
            recovery_summary=row["recovery_summary"],
            model_name=row["model_name"],
            input_tokens=row["input_tokens"],
            output_tokens=row["output_tokens"],
            estimated_cost_usd=row["estimated_cost_usd"],
            duration_ms=row["duration_ms"],
            generated_at=datetime.fromisoformat(row["generated_at"]),
            error_message=row["error_message"],
        )
