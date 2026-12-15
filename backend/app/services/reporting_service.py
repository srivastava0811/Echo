"""Reporting & Historical Comparison Service decoupled cleanly from browser execution."""

from __future__ import annotations

from datetime import datetime, timezone
import time
from typing import TYPE_CHECKING, Any, Callable
from uuid import uuid4

from app.agents.base_agent import AgentContext
from app.agents.reporter.agent import ReporterAgent
from app.agents.reporter.schemas import ReporterInput
from app.database.execution_repository import SQLiteSnapshotRepository
from app.database.phase3_repository import (
    SQLiteRecoveryRepository,
    SQLiteReportRepository,
)
from app.providers.llm.base import BaseLLMProvider
from app.reporting.report_builder import (
    build_deterministic_report,
    summarize_recovery_for_report,
)
from app.reporting.report_validator import validate_and_ground_report_output
from app.reporting.snapshot_comparator import compare_result_snapshots
from app.reporting.snapshot_manager import compute_input_fingerprint
from app.schemas.events import RunEventType
from app.schemas.execution import ExecutionRecord, ExecutionStatus
from app.schemas.report import (
    ExecutionReport,
    ReportMode,
    ReportingStatus,
    SnapshotComparisonResult,
)

if TYPE_CHECKING:
    from app.orchestrator.events import RunEventManager


class ReportingService:
    """Handles historical snapshot comparison and Reporter Agent execution safely."""

    def __init__(
        self,
        *,
        snapshot_repo: SQLiteSnapshotRepository,
        recovery_repo: SQLiteRecoveryRepository,
        report_repo: SQLiteReportRepository,
        event_manager: RunEventManager,
        llm_resolver: Callable[[], BaseLLMProvider | None] | None = None,
        model_name: str = "gemini-2.5-flash",
    ) -> None:
        self.snapshot_repo = snapshot_repo
        self.recovery_repo = recovery_repo
        self.report_repo = report_repo
        self.event_manager = event_manager
        self.llm_resolver = llm_resolver
        self.model_name = model_name

    def compare_execution_to_baseline(
        self, record: ExecutionRecord
    ) -> SnapshotComparisonResult:
        current_snap = self.snapshot_repo.get_by_execution_id(record.execution_id)
        if current_snap is None:
            input_fp = compute_input_fingerprint(record.sanitized_inputs)
            prev_snap = self.snapshot_repo.get_latest_comparable(
                workflow_id=record.workflow_id,
                workflow_version=record.workflow_version,
                input_fingerprint=input_fp,
            )
            return compare_result_snapshots(
                prev_snap, current_snap, current_execution_id=record.execution_id
            )

        prev_snap = self.snapshot_repo.get_latest_comparable(
            workflow_id=current_snap.workflow_id,
            workflow_version=current_snap.workflow_version,
            input_fingerprint=current_snap.input_fingerprint,
            exclude_snapshot_id=current_snap.id,
        )
        return compare_result_snapshots(
            prev_snap, current_snap, current_execution_id=record.execution_id
        )

    async def generate_execution_report(
        self,
        record: ExecutionRecord,
        *,
        task_objective: str,
        mode: ReportMode = ReportMode.AUTO,
        regenerate: bool = False,
        emit_events: bool = True,
    ) -> ExecutionReport:
        """Compute deterministic comparison + generate & persist a grounded ExecutionReport."""
        if not regenerate:
            existing = self.report_repo.get_latest_by_execution(record.execution_id)
            if existing is not None and existing.status == ReportingStatus.COMPLETED:
                if mode != ReportMode.AI or existing.generation_mode == "ai":
                    return existing

        t0 = time.perf_counter()
        comparison = self.compare_execution_to_baseline(record)
        recovery_attempts = self.recovery_repo.list_attempts_by_execution(record.execution_id)
        recovery_summary = summarize_recovery_for_report(recovery_attempts)

        if emit_events:
            await self.event_manager.emit(
                record.run_id,
                RunEventType.COMPARISON_COMPLETED,
                "snapshot_comparison",
                "succeeded" if comparison.compatible else "skipped",
                comparison.summary_text,
                metadata={
                    "compatible": comparison.compatible,
                    "baseline_execution_id": comparison.baseline_execution_id,
                    "added": len(comparison.added),
                    "modified": len(comparison.modified),
                    "removed": len(comparison.removed),
                },
            )

        provider = self.llm_resolver() if self.llm_resolver else None
        should_invoke_ai = mode == ReportMode.AI or (
            mode == ReportMode.AUTO
            and provider is not None
            and (
                bool(record.extracted_outputs)
                or (comparison.compatible and bool(comparison.added or comparison.modified or comparison.removed))
                or any(a.status == "succeeded" for a in recovery_attempts)
            )
        )

        if not should_invoke_ai or provider is None:
            report = build_deterministic_report(
                record,
                task_objective=task_objective,
                comparison=comparison,
                recovery_attempts=recovery_attempts,
            )
            self.report_repo.save_report(report)
            if emit_events:
                await self.event_manager.emit(
                    record.run_id,
                    RunEventType.REPORT_COMPLETED,
                    "reporter_agent",
                    "skipped" if mode != ReportMode.AI else "succeeded",
                    report.executive_summary,
                    duration_ms=report.duration_ms,
                    metadata={
                        "report_id": report.id,
                        "generation_mode": "deterministic",
                    },
                )
            return report

        if emit_events:
            await self.event_manager.emit(
                record.run_id,
                RunEventType.REPORT_STARTED,
                "reporter_agent",
                "running",
                "Reporter Agent analyzing execution outputs and changes",
                metadata={"execution_id": record.execution_id},
            )

        reporter_input = ReporterInput(
            deterministic_metrics={"output_record_counts": {out.output_id: len(out.value) if isinstance(out.value, list) else 1 for out in record.extracted_outputs if out.valid},
                "completed_steps": record.completed_step_count, "duration_ms": record.duration_ms,
                "recovery_count": sum(a.status == "succeeded" and a.validation_passed for a in recovery_attempts),
                "added": len(comparison.added) if comparison.compatible else 0,
                "modified": len(comparison.modified) if comparison.compatible else 0,
                "removed": len(comparison.removed) if comparison.compatible else 0},
            execution_id=record.execution_id,
            workflow_id=record.workflow_id,
            workflow_name=record.workflow_name,
            workflow_version=record.workflow_version,
            task_objective=task_objective,
            sanitized_inputs=record.sanitized_inputs,
            execution_status=record.status.value,
            duration_ms=record.duration_ms,
            completed_steps=[
                sr.step_name or sr.step_id
                for sr in record.step_results
                if sr.status == ExecutionStatus.SUCCEEDED
            ],
            failed_step_id=record.failed_step_id,
            incomplete_work=record.summary.incomplete_work if record.summary else [],
            validated_outputs=[o for o in record.extracted_outputs if o.valid],
            source_references=list(record.sources_checked),
            recovery_attempts=recovery_attempts,
            comparison=comparison,
            deterministic_summary_text=(
                record.summary.summary_text if record.summary else ""
            ),
            errors=record.summary.errors if record.summary else [],
        )

        async def _emit_reporter(
            event_type: RunEventType,
            node_id: str,
            status: str,
            message: str,
            duration_ms: int | None,
            metadata: dict[str, Any],
        ) -> None:
            if emit_events:
                await self.event_manager.emit(
                    record.run_id,
                    event_type,
                    node_id,
                    status,
                    message,
                    duration_ms=duration_ms,
                    metadata=metadata,
                )

        try:
            agent = ReporterAgent(provider, model=self.model_name, max_retries=1)
            agent_res = await agent.run(
                reporter_input,
                AgentContext(
                    run_id=record.run_id,
                    node_id="reporter_agent",
                    emit_event=_emit_reporter,
                ),
            )
            grounded = validate_and_ground_report_output(agent_res.output, reporter_input)
            duration_ms = int((time.perf_counter() - t0) * 1000)

            report = ExecutionReport(
                id=f"rpt_{uuid4().hex[:12]}",
                execution_id=record.execution_id,
                workflow_id=record.workflow_id,
                workflow_version=record.workflow_version,
                status=ReportingStatus.COMPLETED,
                generation_mode="ai",
                title=grounded.title,
                executive_summary=grounded.executive_summary,
                execution_status=record.status.value,
                key_findings=grounded.key_findings,
                accomplishments=grounded.accomplishments,
                detected_changes=grounded.detected_changes,
                warnings=grounded.warnings,
                incomplete_work=grounded.incomplete_work,
                source_references=grounded.source_references,
                recommended_next_steps=grounded.recommended_next_steps,
                comparison=comparison,
                recovery_summary=recovery_summary,
                model_name=agent_res.metadata.model,
                input_tokens=agent_res.metadata.input_tokens,
                output_tokens=agent_res.metadata.output_tokens,
                estimated_cost_usd=agent_res.metadata.estimated_cost_usd,
                duration_ms=duration_ms,
                generated_at=datetime.now(timezone.utc),
            )
            self.report_repo.save_report(report)
            if emit_events:
                await self.event_manager.emit(
                    record.run_id,
                    RunEventType.REPORT_COMPLETED,
                    "reporter_agent",
                    "succeeded",
                    report.executive_summary,
                    duration_ms=duration_ms,
                    metadata={
                        "report_id": report.id,
                        "generation_mode": "ai",
                        "model": agent_res.metadata.model,
                    },
                )
            return report
        except Exception as exc:
            err_msg = str(exc)[:300]
            fallback = build_deterministic_report(
                record,
                task_objective=task_objective,
                comparison=comparison,
                recovery_attempts=recovery_attempts,
                error_message=err_msg,
            )
            self.report_repo.save_report(fallback)
            if emit_events:
                await self.event_manager.emit(
                    record.run_id,
                    RunEventType.REPORT_FAILED,
                    "reporter_agent",
                    "failed",
                    f"AI report failed ({err_msg}); saved deterministic summary instead.",
                    duration_ms=int((time.perf_counter() - t0) * 1000),
                    metadata={"report_id": fallback.id, "error": err_msg},
                )
            return fallback
