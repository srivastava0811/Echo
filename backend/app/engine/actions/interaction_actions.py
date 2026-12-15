"""Deterministic DOM interaction Playwright action handlers."""

from __future__ import annotations

from app.core.exceptions import AppError
from app.engine.actions.base import ActionExecutionContext, ActionHandlerResult
from app.engine.element_resolver import ResolvedElement, resolve_target_element


async def _resolve_or_override(ctx: ActionExecutionContext) -> ResolvedElement:
    if ctx.override_locator is not None:
        return ResolvedElement(
            locator=ctx.override_locator,
            selector_used=ctx.override_selector_desc or "recovered_locator",
            strategy="recovery",
        )
    assert ctx.step.target is not None
    return await resolve_target_element(
        ctx.page, ctx.step.target, timeout_ms=ctx.timeout_ms
    )


async def _capture_baseline(ctx: ActionExecutionContext) -> None:
    try:
        ctx.baseline_page_text = (await ctx.page.locator("body").inner_text(timeout=1500))[:2000]
    except Exception:
        pass


async def handle_click(ctx: ActionExecutionContext) -> ActionHandlerResult:
    if ctx.step.target is None and ctx.override_locator is None:
        raise AppError(
            code="ACTION_TARGET_MISSING",
            message=f"Click step '{ctx.step.id}' requires a target.",
            status_code=422,
        )
    await _capture_baseline(ctx)
    resolved = await _resolve_or_override(ctx)
    button = ctx.resolved_parameters.button or "left"
    await resolved.locator.click(button=button, timeout=ctx.timeout_ms)
    return ActionHandlerResult(selector_used=resolved.selector_used)


async def handle_fill(ctx: ActionExecutionContext) -> ActionHandlerResult:
    if ctx.step.target is None and ctx.override_locator is None:
        raise AppError(
            code="ACTION_TARGET_MISSING",
            message=f"Fill step '{ctx.step.id}' requires a target.",
            status_code=422,
        )
    value = ctx.resolved_parameters.value
    if value is None:
        raise AppError(
            code="ACTION_PARAMETER_ERROR",
            message=f"Fill step '{ctx.step.id}' requires 'value'.",
            status_code=422,
        )
    resolved = await _resolve_or_override(ctx)
    await resolved.locator.fill(value, timeout=ctx.timeout_ms)
    if await resolved.locator.input_value(timeout=ctx.timeout_ms) != value:
        raise AppError(code="OUTCOME_VALIDATION_FAILED", message="Input did not retain the requested value.", status_code=422)
    return ActionHandlerResult(selector_used=resolved.selector_used, validation_passed=True,
        validation_details="Input retained the requested value.")


async def handle_select(ctx: ActionExecutionContext) -> ActionHandlerResult:
    if ctx.step.target is None and ctx.override_locator is None:
        raise AppError(
            code="ACTION_TARGET_MISSING",
            message=f"Select step '{ctx.step.id}' requires a target.",
            status_code=422,
        )
    resolved = await _resolve_or_override(ctx)
    await _capture_baseline(ctx)
    if ctx.resolved_parameters.option_value is not None:
        await resolved.locator.select_option(
            value=ctx.resolved_parameters.option_value, timeout=ctx.timeout_ms
        )
    elif ctx.resolved_parameters.option_label is not None:
        await resolved.locator.select_option(
            label=ctx.resolved_parameters.option_label, timeout=ctx.timeout_ms
        )
    elif ctx.resolved_parameters.value is not None:
        await resolved.locator.select_option(
            ctx.resolved_parameters.value, timeout=ctx.timeout_ms
        )
    else:
        raise AppError(
            code="ACTION_PARAMETER_ERROR",
            message=f"Select step '{ctx.step.id}' requires option_value, option_label, or value.",
            status_code=422,
        )
    return ActionHandlerResult(selector_used=resolved.selector_used)


async def handle_check(ctx: ActionExecutionContext) -> ActionHandlerResult:
    if ctx.step.target is None and ctx.override_locator is None:
        raise AppError(
            code="ACTION_TARGET_MISSING",
            message=f"Check step '{ctx.step.id}' requires a target.",
            status_code=422,
        )
    resolved = await _resolve_or_override(ctx)
    await resolved.locator.check(timeout=ctx.timeout_ms)
    return ActionHandlerResult(selector_used=resolved.selector_used)


async def handle_uncheck(ctx: ActionExecutionContext) -> ActionHandlerResult:
    if ctx.step.target is None and ctx.override_locator is None:
        raise AppError(
            code="ACTION_TARGET_MISSING",
            message=f"Uncheck step '{ctx.step.id}' requires a target.",
            status_code=422,
        )
    resolved = await _resolve_or_override(ctx)
    await resolved.locator.uncheck(timeout=ctx.timeout_ms)
    return ActionHandlerResult(selector_used=resolved.selector_used)


async def handle_radio(ctx: ActionExecutionContext) -> ActionHandlerResult:
    return await handle_check(ctx)


async def handle_submit(ctx: ActionExecutionContext) -> ActionHandlerResult:
    if ctx.step.target is None and ctx.override_locator is None:
        raise AppError(
            code="ACTION_TARGET_MISSING",
            message=f"Submit step '{ctx.step.id}' requires a target.",
            status_code=422,
        )
    await _capture_baseline(ctx)
    resolved = await _resolve_or_override(ctx)
    tag = await resolved.locator.evaluate("el => el.tagName.toLowerCase()")
    if tag == "form":
        # Trigger natural submit button or requestSubmit safely inside form
        submit_btn = resolved.locator.locator('button[type="submit"], input[type="submit"]')
        if await submit_btn.count() == 1:
            await submit_btn.click(timeout=ctx.timeout_ms)
        else:
            await resolved.locator.press("Enter", timeout=ctx.timeout_ms)
    else:
        await resolved.locator.click(timeout=ctx.timeout_ms)
    return ActionHandlerResult(selector_used=resolved.selector_used)
