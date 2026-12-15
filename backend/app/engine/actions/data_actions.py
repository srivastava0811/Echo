"""Deterministic extraction, runtime variable assignment, and explicit validation actions."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.core.exceptions import AppError
from app.engine.actions.base import ActionExecutionContext, ActionHandlerResult
from app.engine.element_resolver import resolve_target_element
from app.engine.result_validator import evaluate_condition
from app.recording.sanitizer import sanitize_text, sanitize_url
from app.schemas.action import ValidationCondition
from app.schemas.execution import ExtractedOutput
from app.schemas.variable import OutputDataType


async def handle_extract(ctx: ActionExecutionContext) -> ActionHandlerResult:
    """Extract authorized visible DOM text or collections into validated ExtractedOutput."""
    if not ctx.permissions.allow_data_extraction:
        raise AppError(
            code="EXTRACTION_NOT_AUTHORIZED",
            message="Data extraction is disabled by workflow permissions.",
            status_code=403,
        )

    params = ctx.resolved_parameters
    output_id = params.output_key or "extracted_output"
    output_def = next((o for o in ctx.workflow.outputs if o.id == output_id), None)

    if output_def is not None and not output_def.approved:
        raise AppError(
            code="OUTPUT_NOT_APPROVED",
            message=f"Output definition '{output_id}' is not approved.",
            status_code=403,
        )

    approved_selectors = set(ctx.permissions.approved_extraction_selectors or [])
    if (
        approved_selectors
        and params.collection_selector
        and params.collection_selector not in approved_selectors
    ):
        raise AppError(
            code="UNAUTHORIZED_EXTRACTION_SELECTOR",
            message=(
                f"Extraction selector '{params.collection_selector}' is not in "
                "permissions.approved_extraction_selectors."
            ),
            status_code=403,
        )

    source_url, _ = sanitize_url(ctx.page.url)
    expected_type = output_def.type if output_def is not None else OutputDataType.ARRAY
    max_items = params.max_items or 50
    extracted_value: Any
    selector_used = ""

    from app.engine.extraction_validation import normalize_field
    from app.schemas.action import ExtractionField
    from app.utils.urls import normalize_origin

    if normalize_origin(ctx.page.url) not in ctx.allowed_origins:
        raise AppError(code="UNAUTHORIZED_ORIGIN", message="Extraction page is outside authorized origins.", status_code=403)
    errors: list[str] = []
    displays: list[dict[str, str]] = []
    repairs: list[dict[str, str]] = []
    completeness = "complete"
    recovery_policy = ctx.step.recovery_policy or ctx.workflow.recovery_policy
    can_recover = ctx.workflow.settings.self_healing and recovery_policy.enabled and recovery_policy.allow_tier1_deterministic and recovery_policy.max_attempts > 0 and not ctx.step.requires_approval
    recovery_started = False
    def start_recovery():
        nonlocal recovery_started
        if not recovery_started:
            from app.engine.execution_budget import consume_recovery
            consume_recovery()
            recovery_started = True
    if params.collection_selector:
        selector = params.collection_selector
        items_loc = ctx.page.locator(selector)
        count = await items_loc.count()
        # Only explicit approved alternatives, within the original visible container.
        if count == 0 and can_recover and params.collection_container and params.collection_evidence == "observed":
            start_recovery()
            container = ctx.page.locator(params.collection_container)
            if await container.count() == 1 and await container.is_visible():
                candidates = []
                for alternative in params.collection_alternatives:
                    matches = container.locator(alternative)
                    if await matches.count() > 0:
                        candidates.append((alternative, matches))
                if len(candidates) == 1:
                    replacement, items_loc = candidates[0]
                    count = await items_loc.count()
                    repairs.append({"field": "$collection", "original": selector, "replacement": replacement})
        fields = params.fields or (output_def.fields if output_def else None) or {}
        if expected_type == OutputDataType.OBJECT and not fields:
            errors.append("Structured object extraction requires explicit fields.")
        if count > max_items:
            errors.append(f"Collection exceeds max_items={max_items}; output is truncated.")
        if count == 0:
            valid_empty = False
            if params.allow_empty and params.collection_container and params.empty_state_selector:
                container = ctx.page.locator(params.collection_container)
                empty_state = ctx.page.locator(params.empty_state_selector)
                valid_empty = (await container.count() == 1 and await container.is_visible()
                    and await empty_state.count() == 1 and await empty_state.is_visible())
            if valid_empty and expected_type == OutputDataType.ARRAY:
                completeness = "empty"
            else:
                errors.append("Collection selector found no records; no verified empty collection.")
                completeness = "missing_container"
        rows = []
        for idx in range(min(count, max_items)):
            card = items_loc.nth(idx)
            if not await card.is_visible():
                errors.append(f"Record {idx + 1} is hidden.")
                continue
            if not fields:
                raw = await card.inner_text(timeout=2000)
                text, _ = sanitize_text(raw, max_length=500)
                if text:
                    rows.append(text)
                else:
                    errors.append(f"Record {idx + 1} is empty.")
                continue
            row, display = {}, {}
            for key, field_selector in fields.items():
                spec = params.field_specs.get(key, ExtractionField())
                sub = card.locator(field_selector)
                used = field_selector
                if await sub.count() == 0 and can_recover and spec.evidence == "observed":
                    start_recovery()
                    candidates = []
                    for alternative in spec.selector_alternatives:
                        candidate = card.locator(alternative)
                        if await candidate.count() == 1 and await candidate.is_visible():
                            duplicate = False
                            for _, existing in candidates:
                                if await candidate.evaluate("(el, other) => el === other", await existing.element_handle()):
                                    duplicate = True
                                    break
                            if not duplicate:
                                candidates.append((alternative, candidate))
                    if len(candidates) == 1:
                        used, sub = candidates[0]
                    elif len(candidates) > 1:
                        errors.append(f"Record {idx + 1}, {key}: ambiguous observed replacements.")
                if await sub.count() != 1 or not await sub.is_visible():
                    if spec.required or await sub.count() > 1:
                        errors.append(f"Record {idx + 1}, {key}: missing, hidden or ambiguous field.")
                    continue
                # inner_text excludes hidden descendants; inputs/credentials are never read.
                if await sub.evaluate("el => ['INPUT','TEXTAREA','SELECT'].includes(el.tagName)"):
                    errors.append(f"Record {idx + 1}, {key}: form values are not extractable.")
                    continue
                raw = await sub.get_attribute("href") if spec.type == "url" else await sub.inner_text(timeout=2000)
                text, _ = sanitize_text(raw or "", max_length=500)
                if spec.type == "url" and text:
                    from urllib.parse import urljoin
                    text, _ = sanitize_url(urljoin(ctx.page.url, text or ""))
                display[key] = text or ""
                try:
                    row[key] = normalize_field(text or "", spec)
                    if used != field_selector:
                        repair = {"field": key, "original": field_selector, "replacement": used}
                        if repair not in repairs:
                            repairs.append(repair)
                except ValueError as exc:
                    if spec.required or text:
                        errors.append(f"Record {idx + 1}, {key}: {exc}.")
            rows.append(row)
            displays.append(display)
        if params.identity_field:
            identities = [row.get(params.identity_field) for row in rows if isinstance(row, dict)]
            if any(v is None or v == "" for v in identities) or len({str(v) for v in identities}) != len(identities):
                errors.append("Stable record identities are missing or duplicated.")
        if expected_type == OutputDataType.OBJECT:
            extracted_value = rows[0] if len(rows) == 1 and isinstance(rows[0], dict) else {}
            if len(rows) != 1:
                errors.append("Expected exactly one structured record.")
        else:
            extracted_value = rows
        selector_used = f"collection={selector}"
    elif ctx.step.target is not None:
        resolved = await resolve_target_element(ctx.page, ctx.step.target, require_enabled=False, timeout_ms=ctx.timeout_ms)
        if await resolved.locator.evaluate("el => !!el.closest('input, textarea, select, [contenteditable], [hidden], [aria-hidden=true]')"):
            raise AppError(code="EXTRACTION_NOT_AUTHORIZED", message="Hidden content and form values cannot be extracted.", status_code=403)
        if params.attribute and params.attribute not in {"href", "title", "aria-label"}:
            raise AppError(code="EXTRACTION_NOT_AUTHORIZED", message="Only visible text and public link/label attributes may be extracted.", status_code=403)
        if params.attribute:
            raw = await resolved.locator.get_attribute(params.attribute, timeout=ctx.timeout_ms)
        else:
            raw = await resolved.locator.inner_text(timeout=ctx.timeout_ms)
        extracted_value, _ = sanitize_text(raw or "", max_length=1000)
        selector_used = resolved.selector_used
    else:
        raise AppError(code="ACTION_PARAMETER_ERROR", message="Extraction requires a collection or target.", status_code=422)

    type_checks = {
        OutputDataType.ARRAY: lambda v: isinstance(v, list),
        OutputDataType.OBJECT: lambda v: isinstance(v, dict) and bool(v),
        OutputDataType.STRING: lambda v: isinstance(v, str) and bool(v),
        OutputDataType.INTEGER: lambda v: type(v) is int,
        OutputDataType.NUMBER: lambda v: type(v) in (int, float),
        OutputDataType.BOOLEAN: lambda v: type(v) is bool,
    }
    if not type_checks[expected_type](extracted_value):
        errors.append(f"Expected nonempty {expected_type.value} output.")
    if errors and completeness == "complete":
        completeness = "partial" if extracted_value else "failed"
    record = ExtractedOutput(
        output_id=output_id, name=output_def.name if output_def else output_id,
        output_type=expected_type.value, source_url=source_url, source_step_id=ctx.step.id,
        extracted_at=datetime.now(timezone.utc), value=extracted_value, valid=not errors,
        validation_error="; ".join(errors)[:2000] if errors else None,
        completeness=completeness, field_errors=errors[:200], display_values=displays,
        field_metadata={k: {key: value for key, value in {"type": spec.type,
            "currency": spec.currency, "unit": spec.unit}.items() if value}
            for k, spec in params.field_specs.items()},
        repairs=repairs, identity_field=params.identity_field,
    )
    ctx.extracted_outputs[output_id] = record
    return ActionHandlerResult(selector_used=selector_used, extracted_output=record)


async def handle_set_variable(ctx: ActionExecutionContext) -> ActionHandlerResult:
    """Assign a validated runtime variable deterministically without code execution."""
    var_name = ctx.resolved_parameters.variable_name
    val = ctx.resolved_parameters.value
    if not var_name:
        raise AppError(
            code="ACTION_PARAMETER_ERROR",
            message=f"set_variable step '{ctx.step.id}' requires parameters.variable_name.",
            status_code=422,
        )
    ctx.runtime_variables[var_name] = val or ""
    return ActionHandlerResult(selector_used=f"var={var_name}")


async def handle_validate(ctx: ActionExecutionContext) -> ActionHandlerResult:
    """Explicit workflow validate step checking an expected condition."""
    params = ctx.resolved_parameters
    if params.condition is None:
        if ctx.step.expected_outcomes:
            from app.engine.result_validator import validate_step_outcomes
            from app.schemas.execution import OutcomeValidationStatus
            status, outcomes = await validate_step_outcomes(ctx.page, ctx.step.expected_outcomes,
                extracted_outputs=ctx.extracted_outputs, baseline_text=ctx.baseline_page_text)
            if status == OutcomeValidationStatus.OUTCOME_VALIDATED:
                return ActionHandlerResult(validation_passed=True, validation_details="Explicit expected conditions passed.")
            raise AppError(code="VALIDATION_FAILED", message="; ".join(o.details or o.condition_type for o in outcomes if not o.passed), status_code=422)
        raise AppError(
            code="ACTION_PARAMETER_ERROR",
            message=f"Validate step '{ctx.step.id}' requires parameters.condition.",
            status_code=422,
        )

    expected = params.expected or (str(params.min_count) if params.min_count is not None else "true")
    target_sel = (
        ctx.step.target.selectors[0]
        if ctx.step.target and ctx.step.target.selectors
        else None
    )
    if target_sel is None and params.collection_selector:
        from app.schemas.selector import ElementSelector, SelectorType

        target_sel = ElementSelector(type=SelectorType.CSS, value=params.collection_selector)

    condition = ValidationCondition(
        type=params.condition,
        expected=expected,
        target_selector=target_sel,
        timeout_ms=min(ctx.timeout_ms, 60000),
    )
    outcome = await evaluate_condition(
        ctx.page,
        condition,
        extracted_outputs=ctx.extracted_outputs,
        baseline_text=ctx.baseline_page_text,
    )
    if not outcome.passed:
        raise AppError(
            code="VALIDATION_FAILED",
            message=f"Validation '{params.condition.value}' failed: {outcome.details}",
            status_code=422,
        )
    return ActionHandlerResult(
        selector_used=f"validate={params.condition.value}",
        validation_passed=True,
        validation_details=outcome.details,
    )
