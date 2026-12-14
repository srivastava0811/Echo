"""Deterministic ExecutionReport builder and safe fallback report generator."""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any
from uuid import uuid4

from app.schemas.execution import ExecutionRecord, ExecutionStatus, ExtractedOutput
from app.schemas.recovery import RecoveryAttemptRecord
from app.schemas.report import (
    ExecutionReport,
    ReportFinding,
    ReportingStatus,
    SnapshotComparisonResult,
)


def _format_output_preview(out: ExtractedOutput) -> str:
    val: Any = out.value
    if isinstance(val, dict):
        if list(val.keys()) == ["text"] and isinstance(val.get("text"), str):
            clean = re.sub(r"\s+", " ", val["text"]).strip()
            return clean[:220] + ("..." if len(clean) > 220 else "")
        pairs = [
            f"{k.replace('_', ' ')}: {v}"
            for k, v in val.items()
            if v not in (None, "")
        ]
        if pairs:
            preview = " · ".join(pairs[:4])
            return preview[:220] + ("..." if len(preview) > 220 else "")
        return f"Collected structured details for {out.name}."

    if isinstance(val, list):
        if len(val) == 0:
            return f"No matching {out.name.lower()} were found on the page."
        labels: list[str] = []
        for item in val[:2]:
            if isinstance(item, dict):
                label = item.get("name") or item.get("title") or item.get("id")
                price = item.get("price")
                if label and price:
                    labels.append(f"{label} ({price})")
                elif label:
                    labels.append(str(label))
            elif item not in (None, ""):
                labels.append(str(item))
        if labels:
            more = f" and {len(val) - len(labels)} more" if len(val) > len(labels) else ""
            return f"Collected {len(val)} item(s), including {', '.join(labels)}{more}."
        return f"Collected {len(val)} item(s) for {out.name}."

    clean = re.sub(r"\s+", " ", str(val or "")).strip()
    return clean[:220] if clean else f"Collected {out.name}."


def summarize_recovery_for_report(attempts: list[RecoveryAttemptRecord]) -> str | None:
    succeeded = [a for a in attempts if a.status == "succeeded"]
    if not succeeded:
        if not attempts:
            return None
        return (
            f"Recovery was attempted {len(attempts)} time(s) after a page element changed, but no safe replacement matched."
        )
    steps_desc = ", ".join(
        f"{a.step_name or a.step_id} ({a.tier.value.replace('_', ' ')})"
        for a in succeeded
    )
    return (
        f"Echo adapted to a website change on {len(succeeded)} step(s) ({steps_desc}) and completed the run."
    )


def build_deterministic_report(
    record: ExecutionRecord,
    *,
    task_objective: str,
    comparison: SnapshotComparisonResult | None,
    recovery_attempts: list[RecoveryAttemptRecord],
    error_message: str | None = None,
) -> ExecutionReport:
    """Build an accurate, source-attributed ExecutionReport purely deterministically."""
    succeeded_steps = [sr for sr in record.step_results if sr.status == ExecutionStatus.SUCCEEDED]
    failed_steps = [sr for sr in record.step_results if sr.status == ExecutionStatus.FAILED]

    findings: list[ReportFinding] = []
    for idx, out in enumerate(record.extracted_outputs):
        if not out.valid:
            continue
        findings.append(
            ReportFinding(
                id=f"finding_{idx + 1}",
                title=out.name,
                description=_format_output_preview(out),
                category="data",
                supporting_output_ids=[out.output_id],
                source_urls=[out.source_url] if out.source_url else [],
            )
        )

    detected_changes: list[str] = []
    if comparison and comparison.compatible:
        for ch in comparison.added:
            detected_changes.append(f"Added: {ch.record_key}")
        for ch in comparison.modified:
            diff_summary = ", ".join(
                f"{d.field}: {d.previous_value} -> {d.current_value}"
                for d in ch.field_diffs
            )
            detected_changes.append(f"Modified {ch.record_key} ({diff_summary})")
        for ch in comparison.removed:
            detected_changes.append(f"Removed: {ch.record_key}")

        if detected_changes:
            findings.append(
                ReportFinding(
                    id="finding_changes",
                    title="Changes since previous run",
                    description=(
                        f"Detected {len(comparison.added)} added, {len(comparison.modified)} updated, "
                        f"and {len(comparison.removed)} removed item(s)."
                    ),
                    category="change",
                    source_urls=list(record.sources_checked),
                )
            )

    recovery_summary = summarize_recovery_for_report(recovery_attempts)
    if recovery_summary:
        findings.append(
            ReportFinding(
                id="finding_recovery",
                title="Self-healing recovery",
                description=recovery_summary,
                category="recovery",
                source_urls=list(record.sources_checked),
            )
        )

    accomplishments = [
        f"{sr.step_name or sr.step_id}"
        + (f" (self-healed via Tier {sr.recovery_tier_used})" if sr.recovery_tier_used else "")
        for sr in succeeded_steps
    ]

    incomplete_work = list(record.summary.incomplete_work) if record.summary else []
    warnings = [sr.error_message for sr in failed_steps if sr.error_message]
    if error_message:
        warnings.append(f"AI summary unavailable — showing deterministic report ({error_message}).")

    next_steps: list[str] = []
    if record.status == ExecutionStatus.FAILED:
        next_steps.append("Inspect the failed step or re-run the automation.")
    elif comparison and not comparison.compatible and record.extracted_outputs:
        next_steps.append("Run this automation again later with the same inputs to highlight what changed.")

    if record.status in (ExecutionStatus.COMPLETED, ExecutionStatus.SUCCEEDED):
        if findings:
            exec_summary = (
                f"Completed all {record.completed_step_count} steps cleanly and gathered "
                f"{len([o for o in record.extracted_outputs if o.valid])} verified result(s)."
            )
        else:
            exec_summary = (
                f"Completed all {record.completed_step_count} steps across "
                f"{len(record.sources_checked) or 1} page(s)."
            )
        if detected_changes:
            exec_summary += f" {len(detected_changes)} change(s) detected compared to the previous run."
        elif recovery_summary and any(a.status == "succeeded" for a in recovery_attempts):
            exec_summary += f" {recovery_summary}"
    else:
        exec_summary = (
            f"Stopped with status '{record.status.value}' after completing "
            f"{record.completed_step_count} of {record.total_steps} step(s)."
        )

    return ExecutionReport(
        id=f"rpt_{uuid4().hex[:12]}",
        execution_id=record.execution_id,
        workflow_id=record.workflow_id,
        workflow_version=record.workflow_version,
        status=ReportingStatus.FAILED if error_message else ReportingStatus.COMPLETED,
        generation_mode="deterministic",
        title=record.workflow_name,
        executive_summary=exec_summary,
        execution_status=record.status.value,
        key_findings=findings,
        accomplishments=accomplishments,
        detected_changes=detected_changes,
        warnings=warnings,
        incomplete_work=incomplete_work,
        source_references=list(record.sources_checked),
        recommended_next_steps=next_steps,
        comparison=comparison,
        recovery_summary=recovery_summary,
        generated_at=datetime.now(timezone.utc),
        error_message=error_message,
    )
