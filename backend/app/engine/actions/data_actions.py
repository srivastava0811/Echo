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

    if params.collection_selector:
        items_loc = ctx.page.locator(params.collection_selector)
        count = min(await items_loc.count(), max_items)
        rows: list[dict[str, str] | str] = []
        fields = params.fields or (output_def.fields if output_def else None) or {}

        for idx in range(count):
            card = items_loc.nth(idx)
            if not await card.is_visible():
                continue
            if fields:
                row: dict[str, str] = {}
                for field_key, field_sel in fields.items():
                    sub = card.locator(field_sel)
                    if await sub.count() > 0:
                        raw_text = await sub.first.inner_text(timeout=2000)
                        clean_text, _ = sanitize_text(raw_text, max_length=500)
                        row[field_key] = clean_text or ""
                    else:
                        row[field_key] = ""
                if any(row.values()):
                    rows.append(row)
            else:
                raw_text = await card.inner_text(timeout=2000)
                clean_text, _ = sanitize_text(raw_text, max_length=500)
                if clean_text:
                    rows.append(clean_text)

        if expected_type == OutputDataType.OBJECT:
            if rows and isinstance(rows[0], dict):
                extracted_value = rows[0]
            elif rows and isinstance(rows[0], str):
                extracted_value = {"text": rows[0]}
            elif count > 0 and await items_loc.first.is_visible():
                raw_text = await items_loc.first.inner_text(timeout=2000)
                clean_text, _ = sanitize_text(raw_text, max_length=1500)
                extracted_value = {"text": clean_text} if clean_text else {}
            else:
                extracted_value = {}
        else:
            extracted_value = rows
        selector_used = f"collection={params.collection_selector}"
    elif ctx.step.target is not None:
        resolved = await resolve_target_element(
            ctx.page, ctx.step.target, require_enabled=False, timeout_ms=ctx.timeout_ms
        )
        if params.attribute:
            raw_val = await resolved.locator.get_attribute(
                params.attribute, timeout=ctx.timeout_ms
            )
            clean_val, _ = sanitize_text(raw_val or "", max_length=1000)
            extracted_value = clean_val or ""
        else:
            raw_val = await resolved.locator.inner_text(timeout=ctx.timeout_ms)
            clean_val, _ = sanitize_text(raw_val, max_length=1000)
            extracted_value = clean_val or ""
        selector_used = resolved.selector_used
    else:
        raise AppError(
            code="ACTION_PARAMETER_ERROR",
            message=(
                f"Extract step '{ctx.step.id}' requires parameters.collection_selector "
                "or a target element."
            ),
            status_code=422,
        )

    valid = True
    validation_error: str | None = None
    if expected_type == OutputDataType.ARRAY and not isinstance(extracted_value, list):
        valid = False
        validation_error = f"Expected array output for '{output_id}'."
    elif expected_type == OutputDataType.OBJECT and not isinstance(extracted_value, dict):
        valid = False
        validation_error = f"Expected object output for '{output_id}'."
    elif expected_type == OutputDataType.STRING and not isinstance(extracted_value, str):
        valid = False
        validation_error = f"Expected string output for '{output_id}'."

    record = ExtractedOutput(
        output_id=output_id,
        name=output_def.name if output_def is not None else output_id,
        output_type=expected_type.value,
        source_url=source_url,
        source_step_id=ctx.step.id,
        extracted_at=datetime.now(timezone.utc),
        value=extracted_value,
        valid=valid,
        validation_error=validation_error,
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
