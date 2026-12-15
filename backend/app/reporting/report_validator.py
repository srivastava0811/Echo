"""Deterministic grounding and source attribution validator for Reporter Agent output."""

from __future__ import annotations

from urllib.parse import urlparse
import json
import re

from app.agents.reporter.schemas import ReporterInput, ReporterStructuredOutput
from app.schemas.report import ReportFinding


def _is_safe_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def validate_and_ground_report_output(
    raw: ReporterStructuredOutput,
    payload: ReporterInput,
) -> ReporterStructuredOutput:
    """Ensure every source reference and finding is strictly grounded in actual execution data."""
    allowed_urls = {u for u in payload.source_references if _is_safe_url(u)}
    for out in payload.validated_outputs:
        if _is_safe_url(out.source_url):
            allowed_urls.add(out.source_url)

    allowed_output_ids = {out.output_id for out in payload.validated_outputs if out.valid}
    evidence = payload.model_dump(mode="json")
    evidence["calculated_metrics"] = {
        "record_counts": [len(o.value) if isinstance(o.value, list) else 1 for o in payload.validated_outputs if o.valid],
        "completed_steps": len(payload.completed_steps), "duration_ms": payload.duration_ms,
        "duration_seconds": round(payload.duration_ms / 1000, 3),
        "recoveries": sum(a.status == "succeeded" and a.validation_passed for a in payload.recovery_attempts),
        "added": len(payload.comparison.added) if payload.comparison else 0,
        "modified": len(payload.comparison.modified) if payload.comparison else 0,
        "removed": len(payload.comparison.removed) if payload.comparison else 0,
    }
    number_re = re.compile(r"(?<![A-Za-z])[-+]?\d[\d,]*(?:\.\d+)?")
    allowed_numbers = {float(n.replace(",", "")) for n in number_re.findall(json.dumps(evidence))}
    factual_text = " ".join([raw.executive_summary, *raw.accomplishments, *raw.detected_changes,
        *(f.title + " " + f.description for f in raw.key_findings)])
    if any(float(n.replace(",", "")) not in allowed_numbers for n in number_re.findall(factual_text)):
        raise ValueError("Report contains a numeric claim absent from validated evidence or deterministic calculations.")
    if raw.detected_changes and (payload.comparison is None or not payload.comparison.compatible):
        raise ValueError("Report claims historical changes without a compatible baseline.")

    cleaned_sources = [u for u in raw.source_references if u in allowed_urls]
    if not cleaned_sources and allowed_urls:
        cleaned_sources = sorted(allowed_urls)

    cleaned_findings: list[ReportFinding] = []
    for finding in raw.key_findings:
        valid_urls = [u for u in finding.source_urls if u in allowed_urls]
        valid_out_ids = [oid for oid in finding.supporting_output_ids if oid in allowed_output_ids]
        if finding.category == "data":
            output_sources = {out.source_url for out in payload.validated_outputs if out.output_id in valid_out_ids and out.valid}
            valid_urls = [url for url in valid_urls if url in output_sources]
        if finding.category == "data" and (not valid_out_ids or not valid_urls):
            raise ValueError("Data findings must cite a validated output and its actual source.")
        if finding.category == "recovery" and not any(a.status == "succeeded" and a.validation_passed for a in payload.recovery_attempts):
            raise ValueError("Recovery claim has no validated recovery evidence.")
        if finding.category == "change" and not (payload.comparison and payload.comparison.compatible):
            raise ValueError("Change finding has no compatible comparison.")
        cleaned_findings.append(
            finding.model_copy(
                update={
                    "source_urls": valid_urls,
                    "supporting_output_ids": valid_out_ids,
                }
            )
        )

    incomplete = list(raw.incomplete_work)
    for item in payload.incomplete_work:
        if item not in incomplete:
            incomplete.append(item)

    return raw.model_copy(
        update={
            "key_findings": cleaned_findings,
            "source_references": cleaned_sources,
            "incomplete_work": incomplete,
        }
    )
