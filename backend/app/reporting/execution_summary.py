"""Deterministic non-AI execution summary builder strictly reflecting observed data."""

from __future__ import annotations

from app.schemas.execution import (
    ExecutionRecord,
    ExecutionStatus,
    ExecutionSummaryReport,
    OutcomeValidationStatus,
)


def build_execution_summary(
    record: ExecutionRecord,
    *,
    total_steps: int,
) -> ExecutionSummaryReport:
    """Assemble an accurate deterministic summary strictly from ExecutionRecord."""
    completed_steps = sum(
        1 for sr in record.step_results if sr.status == ExecutionStatus.SUCCEEDED
    )
    failed_steps = sum(
        1
        for sr in record.step_results
        if sr.status in (ExecutionStatus.FAILED, ExecutionStatus.OUTCOME_UNCERTAIN)
    )

    output_counts: dict[str, int] = {}
    for out in record.extracted_outputs:
        if isinstance(out.value, list):
            output_counts[out.output_id] = len(out.value)
        elif isinstance(out.value, dict):
            output_counts[out.output_id] = len(out.value)
        elif out.value not in (None, ""):
            output_counts[out.output_id] = 1
        else:
            output_counts[out.output_id] = 0

    errors = [
        f"{sr.step_id}: {sr.error_message}"
        for sr in record.step_results
        if sr.error_message
    ]
    if record.error_summary and record.error_summary not in errors:
        errors.append(record.error_summary)

    incomplete_work: list[str] = []
    if completed_steps < total_steps:
        incomplete_work.append(
            f"{total_steps - completed_steps} of {total_steps} step(s) did not complete."
        )
    if record.validation_status == OutcomeValidationStatus.OUTCOME_UNCERTAIN:
        incomplete_work.append("Outcome validation was uncertain; results were not marked verified.")

    results_validated = (
        record.status in (ExecutionStatus.SUCCEEDED, ExecutionStatus.COMPLETED)
        and record.validation_status
        in (
            OutcomeValidationStatus.ACTION_COMPLETED,
            OutcomeValidationStatus.OUTCOME_VALIDATED,
        )
    )

    if record.status in (ExecutionStatus.SUCCEEDED, ExecutionStatus.COMPLETED):
        out_desc = ", ".join(f"{k}: {v}" for k, v in output_counts.items()) or "no extracted items"
        summary_text = (
            f"Workflow '{record.workflow_name}' completed {completed_steps}/{total_steps} steps "
            f"in {record.duration_ms} ms ({out_desc})."
        )
    elif record.status == ExecutionStatus.CANCELLED:
        summary_text = (
            f"Workflow '{record.workflow_name}' was cancelled after {completed_steps}/{total_steps} steps."
        )
    else:
        summary_text = (
            f"Workflow '{record.workflow_name}' stopped at step '{record.failed_step_id or 'unknown'}' "
            f"({record.status.value}): {record.error_summary or 'See errors.'}"
        )

    return ExecutionSummaryReport(
        workflow_id=record.workflow_id,
        workflow_name=record.workflow_name,
        execution_id=record.execution_id,
        status=record.status,
        trigger_type=record.trigger_type,
        started_at=record.started_at,
        completed_at=record.completed_at,
        duration_ms=record.duration_ms,
        total_steps=total_steps,
        completed_steps=completed_steps,
        failed_steps=failed_steps,
        results_validated=results_validated,
        validation_status=record.validation_status,
        extracted_output_counts=output_counts,
        sources_checked=list(record.sources_checked),
        errors=errors,
        incomplete_work=incomplete_work,
        summary_text=summary_text,
    )
