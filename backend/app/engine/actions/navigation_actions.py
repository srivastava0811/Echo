"""Deterministic navigation, scrolling, and wait Playwright action handlers."""

from __future__ import annotations

import asyncio

from app.core.exceptions import AppError
from app.engine.actions.base import ActionExecutionContext, ActionHandlerResult
from app.utils.urls import normalize_origin


async def handle_navigate(ctx: ActionExecutionContext) -> ActionHandlerResult:
    """Open an explicitly authorized http(s) URL in the isolated Playwright page."""
    url = ctx.resolved_parameters.url
    if not url:
        raise AppError(
            code="ACTION_PARAMETER_ERROR",
            message=f"Navigate step '{ctx.step.id}' is missing 'url'.",
            status_code=422,
        )

    origin = normalize_origin(url)
    if not ctx.permissions.allow_external_navigation and origin not in ctx.allowed_origins:
        raise AppError(
            code="UNAUTHORIZED_ORIGIN",
            message=f"Navigation target '{origin}' is outside approved execution origins.",
            status_code=403,
        )

    await ctx.page.goto(url, wait_until="domcontentloaded", timeout=ctx.timeout_ms)
    # Double-check final landed origin against redirect escapes
    landed = ctx.page.url
    if not landed.startswith("about:blank"):
        landed_origin = normalize_origin(landed)
        if (
            not ctx.permissions.allow_external_navigation
            and landed_origin not in ctx.allowed_origins
        ):
            raise AppError(
                code="UNAUTHORIZED_REDIRECT",
                message=f"Navigation redirected to unauthorized origin '{landed_origin}'.",
                status_code=403,
            )

    try:
        ctx.baseline_page_text = (await ctx.page.locator("body").inner_text(timeout=2000))[:2000]
    except Exception:
        ctx.baseline_page_text = None

    return ActionHandlerResult(selector_used=f"url={url}")


async def handle_scroll(ctx: ActionExecutionContext) -> ActionHandlerResult:
    """Perform bounded window scrolling without executing arbitrary JS."""
    dx = ctx.resolved_parameters.scroll_x or 0
    dy = ctx.resolved_parameters.scroll_y
    if dy is None:
        direction = ctx.resolved_parameters.direction
        if direction == "up":
            dy = -500
        elif direction == "left":
            dx, dy = -400, 0
        elif direction == "right":
            dx, dy = 400, 0
        else:
            dy = 500

    # Use Playwright mouse wheel for bounded deterministic scrolling (no eval)
    await ctx.page.mouse.wheel(dx, dy)
    return ActionHandlerResult(selector_used=f"scroll(dx={dx},dy={dy})")


async def handle_wait(ctx: ActionExecutionContext) -> ActionHandlerResult:
    """Bounded deterministic wait (max 60s validated by schema)."""
    wait_ms = ctx.resolved_parameters.wait_ms
    if wait_ms is None:
        wait_ms = 500
    await asyncio.sleep(min(wait_ms, 60000) / 1000.0)
    return ActionHandlerResult(selector_used=f"wait_ms={wait_ms}")
