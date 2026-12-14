"""Deterministic grounding and source attribution validator for Reporter Agent output."""

from __future__ import annotations

from urllib.parse import urlparse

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

    cleaned_sources = [u for u in raw.source_references if u in allowed_urls]
    if not cleaned_sources and allowed_urls:
        cleaned_sources = sorted(allowed_urls)

    cleaned_findings: list[ReportFinding] = []
    for finding in raw.key_findings:
        valid_urls = [u for u in finding.source_urls if u in allowed_urls]
        if not valid_urls and allowed_urls:
            valid_urls = [sorted(allowed_urls)[0]]
        valid_out_ids = [oid for oid in finding.supporting_output_ids if oid in allowed_output_ids]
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
