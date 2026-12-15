"""Deterministic monitoring condition evaluator supporting threshold transitions."""

from __future__ import annotations

import re
from typing import Any

from app.database.phase4_repository import SQLiteMonitorRepository
from app.schemas.execution import ExecutionRecord, ExecutionStatus, ExtractedOutput
from app.schemas.monitor import (
    ConditionEvaluationResult,
    MonitoringCondition,
    MonitoringConditionType,
)
from app.schemas.report import SnapshotComparisonResult
from app.reporting.output_normalizer import parse_numeric_value, unit_token

_NUM_RE = re.compile(r"[-+]?\d[\d,]*(?:\.\d+)?")


def _parse_numeric(value: Any) -> float | None:
    return parse_numeric_value(value)


def _extract_unit_token(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    if "$" in stripped or "usd" in stripped.lower():
        return "USD"
    if "€" in stripped or "eur" in stripped.lower():
        return "EUR"
    if "£" in stripped or "gbp" in stripped.lower():
        return "GBP"
    if "%" in stripped:
        return "%"
    return None


def _find_field_values(
    outputs: list[ExtractedOutput],
    *,
    output_id: str | None,
    field_name: str,
) -> list[Any]:
    values: list[Any] = []
    target_field = field_name.strip().lower()
    for out in outputs:
        if not out.valid:
            continue
        if output_id and out.output_id != output_id:
            continue
        val = out.value
        if isinstance(val, dict):
            for k, v in val.items():
                if k.strip().lower() == target_field and v is not None:
                    meta = out.field_metadata.get(k, {})
                    values.append((v, meta.get("currency") or meta.get("unit") or unit_token(v)))
        elif isinstance(val, list):
            for item in val:
                if isinstance(item, dict):
                    for k, v in item.items():
                        if k.strip().lower() == target_field and v is not None:
                            meta = out.field_metadata.get(k, {})
                            values.append((v, meta.get("currency") or meta.get("unit") or unit_token(v)))
    return values


def evaluate_monitoring_conditions(
    *,
    monitor_id: str,
    conditions: list[MonitoringCondition],
    record: ExecutionRecord,
    comparison: SnapshotComparisonResult | None,
    monitor_repo: SQLiteMonitorRepository,
) -> list[ConditionEvaluationResult]:
    """Deterministically evaluate monitoring conditions with transition state tracking."""
    results: list[ConditionEvaluationResult] = []
    added_cnt = len(comparison.added) if comparison and comparison.compatible else 0
    modified_cnt = len(comparison.modified) if comparison and comparison.compatible else 0
    removed_cnt = len(comparison.removed) if comparison and comparison.compatible else 0

    for cond in conditions:
        ctype = cond.condition_type
        prev_matched, prev_observed = monitor_repo.get_condition_state(monitor_id, cond.id)

        if ctype == MonitoringConditionType.EXECUTION_FAILED:
            matched = record.status in (
                ExecutionStatus.FAILED,
                ExecutionStatus.OUTCOME_UNCERTAIN,
            )
            results.append(
                ConditionEvaluationResult(
                    condition_id=cond.id,
                    condition_type=ctype,
                    matched=matched,
                    notified=matched and (cond.repeat_notify or not cond.transition_only or not prev_matched),
                    observed_value=record.status.value,
                    explanation=(
                        f"Execution ended with status '{record.status.value}'."
                        if matched
                        else "Execution completed without failure."
                    ),
                )
            )
            monitor_repo.save_condition_state(
                monitor_id, cond.id, matched=matched, observed_value=record.status.value
            )
            continue

        if ctype == MonitoringConditionType.HUMAN_APPROVAL_REQUIRED:
            matched = record.status == ExecutionStatus.AWAITING_APPROVAL
            results.append(
                ConditionEvaluationResult(
                    condition_id=cond.id,
                    condition_type=ctype,
                    matched=matched,
                    notified=matched,
                    observed_value=record.status.value,
                    explanation=(
                        "Human review required to confirm a recovery action."
                        if matched
                        else "No human intervention required."
                    ),
                )
            )
            monitor_repo.save_condition_state(
                monitor_id, cond.id, matched=matched, observed_value=record.status.value
            )
            continue

        if ctype == MonitoringConditionType.EVERY_COMPLETED_EXECUTION:
            matched = record.status in (ExecutionStatus.COMPLETED, ExecutionStatus.SUCCEEDED)
            results.append(
                ConditionEvaluationResult(
                    condition_id=cond.id,
                    condition_type=ctype,
                    matched=matched,
                    notified=matched,
                    observed_value=record.status.value,
                    explanation=(
                        "Execution completed successfully."
                        if matched
                        else f"Execution status is '{record.status.value}'."
                    ),
                )
            )
            monitor_repo.save_condition_state(
                monitor_id, cond.id, matched=matched, observed_value=record.status.value
            )
            continue

        if record.status not in (ExecutionStatus.COMPLETED, ExecutionStatus.SUCCEEDED) or any(
                not out.valid or out.completeness not in {"complete", "empty"} for out in record.extracted_outputs):
            results.append(ConditionEvaluationResult(condition_id=cond.id, condition_type=ctype, matched=False,
                explanation="Data conditions require a complete validated execution.", skipped_reason="incomplete_execution"))
            continue

        if ctype == MonitoringConditionType.ANY_MEANINGFUL_CHANGE:
            if comparison is None or not comparison.compatible:
                results.append(
                    ConditionEvaluationResult(
                        condition_id=cond.id,
                        condition_type=ctype,
                        matched=False,
                        notified=False,
                        explanation="No compatible comparison baseline available yet.",
                        skipped_reason="incompatible_or_missing_baseline",
                    )
                )
                continue
            total = added_cnt + modified_cnt + removed_cnt
            matched = total > 0
            results.append(
                ConditionEvaluationResult(
                    condition_id=cond.id,
                    condition_type=ctype,
                    matched=matched,
                    notified=matched,
                    observed_value=f"{total} change(s)",
                    explanation=comparison.summary_text,
                )
            )
            monitor_repo.save_condition_state(
                monitor_id, cond.id, matched=matched, observed_value=str(total)
            )
            continue

        if ctype == MonitoringConditionType.NEW_RECORD_DISCOVERED:
            if comparison is None or not comparison.compatible:
                results.append(
                    ConditionEvaluationResult(
                        condition_id=cond.id,
                        condition_type=ctype,
                        matched=False,
                        notified=False,
                        explanation="No compatible comparison baseline available yet.",
                        skipped_reason="incompatible_or_missing_baseline",
                    )
                )
                continue
            matched = added_cnt > 0
            results.append(
                ConditionEvaluationResult(
                    condition_id=cond.id,
                    condition_type=ctype,
                    matched=matched,
                    notified=matched,
                    observed_value=f"{added_cnt} added",
                    explanation=(
                        f"Discovered {added_cnt} new record(s)."
                        if matched
                        else "No new records added since previous baseline."
                    ),
                )
            )
            monitor_repo.save_condition_state(
                monitor_id, cond.id, matched=matched, observed_value=str(added_cnt)
            )
            continue

        if ctype == MonitoringConditionType.RECORD_REMOVED:
            if comparison is None or not comparison.compatible:
                results.append(
                    ConditionEvaluationResult(
                        condition_id=cond.id,
                        condition_type=ctype,
                        matched=False,
                        notified=False,
                        explanation="No compatible comparison baseline available yet.",
                        skipped_reason="incompatible_or_missing_baseline",
                    )
                )
                continue
            matched = removed_cnt > 0
            results.append(
                ConditionEvaluationResult(
                    condition_id=cond.id,
                    condition_type=ctype,
                    matched=matched,
                    notified=matched,
                    observed_value=f"{removed_cnt} removed",
                    explanation=(
                        f"Detected {removed_cnt} removed record(s)."
                        if matched
                        else "No tracked records removed."
                    ),
                )
            )
            monitor_repo.save_condition_state(
                monitor_id, cond.id, matched=matched, observed_value=str(removed_cnt)
            )
            continue

        if ctype == MonitoringConditionType.SELECTED_FIELD_CHANGED:
            if comparison is None or not comparison.compatible or not cond.field_name:
                results.append(
                    ConditionEvaluationResult(
                        condition_id=cond.id,
                        condition_type=ctype,
                        matched=False,
                        notified=False,
                        explanation="Compatible comparison required to detect field changes.",
                        skipped_reason="incompatible_or_missing_baseline",
                    )
                )
                continue
            target_f = cond.field_name.strip().lower()
            matching_diffs = [
                f"{item.record_key}: {d.previous_value} -> {d.current_value}"
                for item in comparison.modified
                for d in item.field_diffs
                if d.field.strip().lower() == target_f
            ]
            matched = len(matching_diffs) > 0
            observed = "; ".join(matching_diffs[:3]) if matching_diffs else None
            results.append(
                ConditionEvaluationResult(
                    condition_id=cond.id,
                    condition_type=ctype,
                    matched=matched,
                    notified=matched,
                    observed_value=observed,
                    explanation=(
                        f"Field '{cond.field_name}' changed: {observed}"
                        if matched
                        else f"Field '{cond.field_name}' unchanged."
                    ),
                )
            )
            monitor_repo.save_condition_state(
                monitor_id, cond.id, matched=matched, observed_value=observed
            )
            continue

        if ctype == MonitoringConditionType.NUMERIC_CHANGED_BY:
            if cond.currency_or_unit:
                units = [unit for _, unit in _find_field_values(record.extracted_outputs, output_id=cond.output_id, field_name=cond.field_name or "")]
                if not units or any(not unit or unit.upper() != cond.currency_or_unit.upper() for unit in units):
                    results.append(ConditionEvaluationResult(condition_id=cond.id, condition_type=ctype, matched=False,
                        explanation="Numeric delta skipped because units or currencies are incompatible or unknown.", skipped_reason="incompatible_unit"))
                    continue
            if comparison is None or not comparison.compatible or not cond.field_name or cond.threshold_value is None:
                results.append(
                    ConditionEvaluationResult(
                        condition_id=cond.id,
                        condition_type=ctype,
                        matched=False,
                        notified=False,
                        explanation="Compatible comparison required to measure numeric delta.",
                        skipped_reason="incompatible_or_missing_baseline",
                    )
                )
                continue
            target_f = cond.field_name.strip().lower()
            triggered_deltas: list[str] = []
            for item in comparison.modified:
                for d in item.field_diffs:
                    if d.field.strip().lower() == target_f and d.numeric_delta is not None:
                        if abs(d.numeric_delta) >= cond.threshold_value:
                            triggered_deltas.append(
                                f"{item.record_key} ({d.numeric_delta:+.2f})"
                            )
            matched = len(triggered_deltas) > 0
            observed = ", ".join(triggered_deltas[:3]) if triggered_deltas else None
            results.append(
                ConditionEvaluationResult(
                    condition_id=cond.id,
                    condition_type=ctype,
                    matched=matched,
                    notified=matched,
                    observed_value=observed,
                    explanation=(
                        f"'{cond.field_name}' changed by >= {cond.threshold_value}: {observed}"
                        if matched
                        else f"No numeric delta >= {cond.threshold_value} for '{cond.field_name}'."
                    ),
                )
            )
            monitor_repo.save_condition_state(
                monitor_id, cond.id, matched=matched, observed_value=observed
            )
            continue

        # NUMERIC_BELOW_THRESHOLD / NUMERIC_ABOVE_THRESHOLD
        assert cond.field_name is not None and cond.threshold_value is not None
        raw_values = _find_field_values(
            record.extracted_outputs,
            output_id=cond.output_id,
            field_name=cond.field_name,
        )
        if not raw_values:
            results.append(
                ConditionEvaluationResult(
                    condition_id=cond.id,
                    condition_type=ctype,
                    matched=False,
                    notified=False,
                    explanation=f"Field '{cond.field_name}' was not present in extracted outputs.",
                    skipped_reason="missing_field",
                )
            )
            continue

        parsed_nums: list[tuple[float, Any]] = []
        unit_mismatch = False
        expected_unit = cond.currency_or_unit.upper() if cond.currency_or_unit else None
        for rv, unit in raw_values:
            if expected_unit and (not unit or unit.upper() != expected_unit):
                unit_mismatch = True
                continue
            num = _parse_numeric(rv)
            if num is not None:
                parsed_nums.append((num, rv))

        if not parsed_nums:
            reason = "incompatible_unit" if unit_mismatch else "non_numeric_value"
            results.append(
                ConditionEvaluationResult(
                    condition_id=cond.id,
                    condition_type=ctype,
                    matched=False,
                    notified=False,
                    explanation=(
                        f"Unit/currency mismatch for '{cond.field_name}'."
                        if unit_mismatch
                        else f"Value for '{cond.field_name}' could not be parsed numerically."
                    ),
                    skipped_reason=reason,
                )
            )
            continue

        if ctype == MonitoringConditionType.NUMERIC_BELOW_THRESHOLD:
            hits = [(n, rv) for n, rv in parsed_nums if n < cond.threshold_value]
            matched = len(hits) > 0
            observed_str = str(hits[0][1]) if hits else str(parsed_nums[0][1])
            should_notify = matched and (
                cond.repeat_notify or not cond.transition_only or not prev_matched
            )
            explanation = (
                f"'{cond.field_name}' ({observed_str}) is below {cond.threshold_value}."
                if matched
                else f"'{cond.field_name}' ({observed_str}) remains at or above {cond.threshold_value}."
            )
        else:
            hits = [(n, rv) for n, rv in parsed_nums if n > cond.threshold_value]
            matched = len(hits) > 0
            observed_str = str(hits[0][1]) if hits else str(parsed_nums[0][1])
            should_notify = matched and (
                cond.repeat_notify or not cond.transition_only or not prev_matched
            )
            explanation = (
                f"'{cond.field_name}' ({observed_str}) is above {cond.threshold_value}."
                if matched
                else f"'{cond.field_name}' ({observed_str}) remains at or below {cond.threshold_value}."
            )

        if matched and not should_notify and prev_matched:
            explanation = f"{explanation} Already notified on initial threshold crossing."

        results.append(
            ConditionEvaluationResult(
                condition_id=cond.id,
                condition_type=ctype,
                matched=matched,
                notified=should_notify,
                observed_value=observed_str,
                explanation=explanation,
            )
        )
        monitor_repo.save_condition_state(
            monitor_id, cond.id, matched=matched, observed_value=observed_str
        )

    return results
