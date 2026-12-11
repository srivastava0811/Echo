"""Playwright Chromium browser lifecycle manager for isolated execution contexts."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from playwright.async_api import Browser, BrowserContext, Page, Playwright, Route, async_playwright

from app.core.exceptions import AppError
from app.core.logging import get_logger
from app.schemas.execution import ExecutionMode
from app.utils.urls import normalize_origin

logger = get_logger("echo.engine.browser")


@dataclass
class BrowserSession:
    """Isolated Chromium context and primary page bound to a single execution."""

    execution_id: str
    browser: Browser
    context: BrowserContext
    page: Page
    allowed_origins: set[str]
    allow_external_navigation: bool


class BrowserManager:
    """Manages Playwright initialization, isolated contexts, and safe cleanup."""

    def __init__(
        self,
        *,
        action_timeout_ms: int = 10000,
        navigation_timeout_ms: int = 15000,
    ) -> None:
        self.action_timeout_ms = action_timeout_ms
        self.navigation_timeout_ms = navigation_timeout_ms
        self._playwright: Playwright | None = None
        self._sessions: dict[str, BrowserSession] = {}
        self._lock = asyncio.Lock()

    async def _ensure_playwright(self) -> Playwright:
        async with self._lock:
            if self._playwright is None:
                self._playwright = await async_playwright().start()
            return self._playwright

    async def open_session(
        self,
        execution_id: str,
        *,
        execution_mode: ExecutionMode,
        allowed_origins: list[str],
        allow_external_navigation: bool = False,
        timeout_ms: int | None = None,
    ) -> BrowserSession:
        """Launch Chromium and open an isolated incognito-like context with origin guards."""
        pw = await self._ensure_playwright()
        headless = execution_mode == ExecutionMode.HEADLESS
        normalized_origins = {normalize_origin(o) for o in allowed_origins if o}

        browser = await pw.chromium.launch(headless=headless)
        try:
            context = await browser.new_context(
                accept_downloads=False,
                viewport={"width": 1280, "height": 840},
            )
            effective_timeout = timeout_ms or self.action_timeout_ms
            context.set_default_timeout(effective_timeout)
            context.set_default_navigation_timeout(
                max(self.navigation_timeout_ms, effective_timeout)
            )

            async def _enforce_navigation_origin(route: Route) -> None:
                req = route.request
                if req.resource_type == "document" and not allow_external_navigation:
                    req_url = req.url
                    lowered = req_url.lower()
                    if lowered.startswith("about:blank"):
                        await route.continue_()
                        return
                    try:
                        req_origin = normalize_origin(req_url)
                    except Exception:
                        await route.abort("blockedbyclient")
                        return
                    if req_origin not in normalized_origins:
                        logger.warning(
                            "Blocked unauthorized document navigation/redirect",
                            extra={
                                "execution_id": execution_id,
                                "blocked_origin": req_origin,
                            },
                        )
                        await route.abort("blockedbyclient")
                        return
                await route.continue_()

            await context.route("**/*", _enforce_navigation_origin)

            page = await context.new_page()

            def _close_unexpected_popup(popup_page: Page) -> None:
                asyncio.create_task(popup_page.close())

            page.on("popup", _close_unexpected_popup)

            session = BrowserSession(
                execution_id=execution_id,
                browser=browser,
                context=context,
                page=page,
                allowed_origins=normalized_origins,
                allow_external_navigation=allow_external_navigation,
            )
            self._sessions[execution_id] = session
            return session
        except Exception as exc:
            await browser.close()
            raise AppError(
                code="BROWSER_LAUNCH_ERROR",
                message=f"Failed to launch isolated Chromium session: {exc}",
                status_code=500,
            ) from exc

    async def close_session(self, execution_id: str) -> None:
        """Close context and browser for execution_id cleanly."""
        session = self._sessions.pop(execution_id, None)
        if session is None:
            return
        try:
            await session.context.close()
        except Exception:
            pass
        try:
            await session.browser.close()
        except Exception:
            pass

    async def shutdown(self) -> None:
        """Close all remaining browser sessions and stop Playwright."""
        for exec_id in list(self._sessions.keys()):
            await self.close_session(exec_id)
        if self._playwright is not None:
            try:
                await self._playwright.stop()
            finally:
                self._playwright = None

    @property
    def active_session_count(self) -> int:
        return len(self._sessions)
