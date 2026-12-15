"""Deterministic historical snapshot comparison engine (no AI required)."""

from __future__ import annotations

from typing import Any

from app.reporting.output_normalizer import (
    normalize_text_value,
    parse_numeric_value,
    values_semantically_equal,
    unit_token,
)
from app.schemas.future_contracts import ResultSnapshot
from app.schemas.report import (
    SnapshotComparisonResult,
    SnapshotFieldDiff,
    SnapshotRecordChange,
)

_ID_CANDIDATE_KEYS = ("id", "sku", "slug", "key", "code", "name", "title", "url", "href")


def _extract_record_key(record: dict[str, Any], identity_field: str | None = None) -> str | None:
    for key in ((identity_field,) if identity_field else _ID_CANDIDATE_KEYS):
        val = record.get(key)
        if val is not None and str(val).strip():
            return normalize_text_value(val).lower()
    return None


def _compare_dict_fields(
    prev: dict[str, Any], curr: dict[str, Any]
) -> list[SnapshotFieldDiff]:
    diffs: list[SnapshotFieldDiff] = []
    all_keys = sorted(set(prev.keys()) | set(curr.keys()))
    for field in all_keys:
        p_val = prev.get(field)
        c_val = curr.get(field)
        if values_semantically_equal(p_val, c_val):
            continue
        p_num = parse_numeric_value(p_val)
        c_num = parse_numeric_value(c_val)
        delta: float | None = None
        pct: float | None = None
        if p_num is not None and c_num is not None and unit_token(p_val) == unit_token(c_val):
            delta = round(c_num - p_num, 4)
            if abs(p_num) > 1e-9:
                pct = round((delta / p_num) * 100.0, 2)
        diffs.append(
            SnapshotFieldDiff(
                field=field,
                previous_value=p_val,
                current_value=c_val,
                numeric_delta=delta,
                percent_change=pct,
            )
        )
    return diffs


def compare_result_snapshots(
    previous: ResultSnapshot | None,
    current: ResultSnapshot | None,
    *,
    current_execution_id: str,
) -> SnapshotComparisonResult:
    """Compare two compatible ResultSnapshots deterministically without false positives."""
    if current is None:
        return SnapshotComparisonResult(
            compatible=False,
            reason="Current execution did not produce a complete validated snapshot.",
            current_execution_id=current_execution_id,
            summary_text="No comparable snapshot was produced for this execution.",
        )

    if not current.complete:
        return SnapshotComparisonResult(
            compatible=False,
            reason="Current execution snapshot is incomplete; skipping change detection to avoid false removals.",
            current_snapshot_id=current.id,
            current_execution_id=current_execution_id,
            summary_text="Execution was incomplete; historical change comparison skipped.",
        )

    if previous is None:
        return SnapshotComparisonResult(
            compatible=False,
            reason="No compatible previous execution baseline found for these workflow inputs.",
            current_snapshot_id=current.id,
            current_execution_id=current_execution_id,
            summary_text="First completed run for these inputs — saved as historical baseline.",
        )

    if (
        previous.workflow_id != current.workflow_id
        or previous.workflow_version != current.workflow_version
        or previous.input_fingerprint != current.input_fingerprint
        or previous.output_schema_version != current.output_schema_version
        or not previous.complete
    ):
        return SnapshotComparisonResult(
            compatible=False,
            reason="Baseline snapshot is from a different workflow version, schema, or input set.",
            baseline_snapshot_id=previous.id,
            baseline_execution_id=previous.execution_id,
            current_snapshot_id=current.id,
            current_execution_id=current_execution_id,
            summary_text="Previous baseline used different workflow settings or inputs.",
        )

    prev_by_output = {out.output_id: out for out in previous.outputs if out.valid}
    curr_by_output = {out.output_id: out for out in current.outputs if out.valid}
    if prev_by_output.keys() != curr_by_output.keys() or any(
            prev_by_output[k].field_metadata != curr_by_output[k].field_metadata or
            prev_by_output[k].identity_field != curr_by_output[k].identity_field for k in prev_by_output):
        return SnapshotComparisonResult(compatible=False, reason="Output fields, units, currencies or identities are incompatible.",
            current_execution_id=current_execution_id, summary_text="Output contracts differ; historical comparison skipped.")

    added: list[SnapshotRecordChange] = []
    removed: list[SnapshotRecordChange] = []
    modified: list[SnapshotRecordChange] = []
    unchanged_count = 0

    for out_id, curr_out in curr_by_output.items():
        prev_out = prev_by_output.get(out_id)
        if prev_out is None:
            continue

        c_val = curr_out.value
        p_val = prev_out.value

        # List of dict records (products, announcements, table rows)
        if isinstance(c_val, list) and isinstance(p_val, list):
            p_map: dict[str, dict[str, Any]] = {}
            c_map: dict[str, dict[str, Any]] = {}
            ambiguous = False

            for item in p_val:
                if not isinstance(item, dict):
                    ambiguous = True
                    break
                key = _extract_record_key(item, prev_out.identity_field)
                if key is None or key in p_map:
                    ambiguous = True
                    break
                p_map[key] = item

            if not ambiguous:
                for item in c_val:
                    if not isinstance(item, dict):
                        ambiguous = True
                        break
                    key = _extract_record_key(item, curr_out.identity_field)
                    if key is None or key in c_map:
                        ambiguous = True
                        break
                    c_map[key] = item

            if ambiguous:
                # Avoid inventing false per-record diffs when identifiers are missing/ambiguous
                if len(p_val) != len(c_val):
                    modified.append(
                        SnapshotRecordChange(
                            record_key=out_id,
                            change_type="modified",
                            field_diffs=[
                                SnapshotFieldDiff(
                                    field="item_count",
                                    previous_value=len(p_val),
                                    current_value=len(c_val),
                                    numeric_delta=float(len(c_val) - len(p_val)),
                                )
                            ],
                        )
                    )
                else:
                    unchanged_count += len(c_val)
                continue

            for key, c_rec in c_map.items():
                if key not in p_map:
                    added.append(
                        SnapshotRecordChange(
                            record_key=key,
                            change_type="added",
                            current_record=c_rec,
                        )
                    )
                else:
                    diffs = _compare_dict_fields(p_map[key], c_rec)
                    if diffs:
                        modified.append(
                            SnapshotRecordChange(
                                record_key=key,
                                change_type="modified",
                                previous_record=p_map[key],
                                current_record=c_rec,
                                field_diffs=diffs,
                            )
                        )
                    else:
                        unchanged_count += 1

            for key, p_rec in p_map.items():
                if key not in c_map:
                    removed.append(
                        SnapshotRecordChange(
                            record_key=key,
                            change_type="removed",
                            previous_record=p_rec,
                        )
                    )

        elif isinstance(c_val, dict) and isinstance(p_val, dict):
            diffs = _compare_dict_fields(p_val, c_val)
            if diffs:
                modified.append(
                    SnapshotRecordChange(
                        record_key=out_id,
                        change_type="modified",
                        previous_record=p_val,
                        current_record=c_val,
                        field_diffs=diffs,
                    )
                )
            else:
                unchanged_count += 1

        else:
            if not values_semantically_equal(p_val, c_val):
                p_num = parse_numeric_value(p_val)
                c_num = parse_numeric_value(c_val)
                delta = round(c_num - p_num, 4) if (p_num is not None and c_num is not None and unit_token(p_val) == unit_token(c_val)) else None
                pct = (
                    round((delta / p_num) * 100.0, 2)
                    if (delta is not None and p_num is not None and abs(p_num) > 1e-9)
                    else None
                )
                modified.append(
                    SnapshotRecordChange(
                        record_key=out_id,
                        change_type="modified",
                        field_diffs=[
                            SnapshotFieldDiff(
                                field="value",
                                previous_value=p_val,
                                current_value=c_val,
                                numeric_delta=delta,
                                percent_change=pct,
                            )
                        ],
                    )
                )
            else:
                unchanged_count += 1

    if not added and not removed and not modified:
        summary_text = (
            f"No changes detected compared to baseline execution {previous.execution_id} "
            f"({unchanged_count} unchanged record(s))."
        )
    else:
        summary_text = (
            f"Compared with {previous.execution_id}: "
            f"{len(added)} added, {len(modified)} modified, {len(removed)} removed, "
            f"{unchanged_count} unchanged."
        )

    return SnapshotComparisonResult(
        compatible=True,
        baseline_snapshot_id=previous.id,
        baseline_execution_id=previous.execution_id,
        current_snapshot_id=current.id,
        current_execution_id=current_execution_id,
        added=added,
        removed=removed,
        modified=modified,
        unchanged_count=unchanged_count,
        summary_text=summary_text,
    )
