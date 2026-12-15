"""Deterministic element resolution and Phase 3 RecoveryRequest builder."""

from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Any

from playwright.async_api import Locator, Page

from app.recording.sanitizer import sanitize_url
from app.schemas.execution import RecoveryRequest
from app.schemas.permissions import PermissionPolicy
from app.schemas.selector import ElementMetadata, SelectorType
from app.schemas.workflow import WorkflowStep, WorkflowTarget


@dataclass
class ResolvedElement:
    """Uniquely resolved, visible, enabled target element."""

    locator: Locator
    selector_used: str
    strategy: str


class ElementResolutionError(Exception):
    """Raised when deterministic element resolution fails without guessing."""

    def __init__(
        self,
        *,
        failure_category: str,
        message: str,
        attempt_history: list[str],
    ) -> None:
        super().__init__(message)
        self.failure_category = failure_category
        self.message = message
        self.attempt_history = attempt_history


def _parse_role_selector(value: str) -> tuple[str, str | None]:
    """Parse stored role selector strings such as 'button:Search' or 'textbox[name=Search]'."""
    named = re.fullmatch(r"([a-z][a-z0-9_-]*)\[name=(.*)\]", value.strip(), re.I)
    if named:
        name = named.group(2).strip()
        if name.startswith('"'):
            name = json.loads(name)
        elif len(name) >= 2 and name[0] == name[-1] == "'":
            name = name[1:-1]
        return named.group(1), name or None
    if ":" in value:
        role_part, name_part = value.split(":", 1)
        return role_part.strip(), name_part.strip() or None
    return value.strip(), None


def _build_candidate_locators(
    page: Page, target: WorkflowTarget
) -> list[tuple[str, str, Locator]]:
    """Order candidate deterministic locators by semantic stability."""
    candidates: list[tuple[str, str, Locator]] = []
    seen_keys: set[tuple[str, str]] = set()

    def _add(strategy: str, desc: str, loc: Locator) -> None:
        key = (strategy, desc)
        if key not in seen_keys:
            seen_keys.add(key)
            candidates.append((strategy, desc, loc))

    if target.test_id:
        _add("test_id", f"test_id={target.test_id}", page.get_by_test_id(target.test_id))

    for sel in target.selectors:
        if sel.type == SelectorType.TEST_ID:
            _add("test_id", f"test_id={sel.value}", page.get_by_test_id(sel.value))

    if target.role and target.accessible_name:
        _add(
            "role",
            f"role={target.role}:{target.accessible_name}",
            page.get_by_role(target.role, name=target.accessible_name, exact=True),
        )

    for sel in target.selectors:
        if sel.type == SelectorType.ROLE:
            role, name = _parse_role_selector(sel.value)
            if role:
                _add(
                    "role",
                    f"role={sel.value}",
                    page.get_by_role(role, name=name, exact=True)
                    if name
                    else page.get_by_role(role),
                )

    if target.associated_label:
        _add(
            "label",
            f"label={target.associated_label}",
            page.get_by_label(target.associated_label, exact=True),
        )
    for sel in target.selectors:
        if sel.type == SelectorType.LABEL:
            _add("label", f"label={sel.value}", page.get_by_label(sel.value, exact=True))

    if target.placeholder:
        _add(
            "placeholder",
            f"placeholder={target.placeholder}",
            page.get_by_placeholder(target.placeholder, exact=True),
        )
    for sel in target.selectors:
        if sel.type == SelectorType.PLACEHOLDER:
            _add(
                "placeholder",
                f"placeholder={sel.value}",
                page.get_by_placeholder(sel.value, exact=True),
            )

    for sel in target.selectors:
        if sel.type == SelectorType.TEXT:
            _add("text", f"text={sel.value}", page.get_by_text(sel.value, exact=True))

    for sel in target.selectors:
        if sel.type == SelectorType.CSS:
            _add("css", f"css={sel.value}", page.locator(sel.value))

    return candidates


async def resolve_target_element(
    page: Page,
    target: WorkflowTarget,
    *,
    require_enabled: bool = True,
    timeout_ms: int = 10000,
) -> ResolvedElement:
    """Resolve target element deterministically without choosing arbitrarily among ambiguous matches."""
    candidates = _build_candidate_locators(page, target)
    if not candidates:
        raise ElementResolutionError(
            failure_category="missing_selectors",
            message="Target has no usable selectors.",
            attempt_history=["no_selectors_defined"],
        )

    attempt_history: list[str] = []
    saw_ambiguous = False
    wait_budget_ms = min(timeout_ms, 2500)

    for strategy, desc, locator in candidates:
        try:
            count = await locator.count()
            if count == 0:
                # Brief wait for first/primary candidate in case DOM is rendering after navigation/click
                try:
                    await locator.first.wait_for(state="attached", timeout=min(wait_budget_ms, 800))
                    count = await locator.count()
                except Exception:
                    count = 0

            if count == 0:
                attempt_history.append(f"{desc} -> 0 matches")
                continue

            if count > 1:
                attempt_history.append(f"{desc} -> ambiguous ({count} matches)")
                saw_ambiguous = True
                continue

            # count == 1: verify visibility and enabled state
            await locator.wait_for(state="visible", timeout=wait_budget_ms)
            if require_enabled:
                enabled = await locator.is_enabled()
                if not enabled:
                    attempt_history.append(f"{desc} -> matched but disabled")
                    raise ElementResolutionError(
                        failure_category="element_disabled",
                        message=f"Matched element '{desc}' is disabled.",
                        attempt_history=attempt_history,
                    )

            attempt_history.append(f"{desc} -> unique visible match")
            return ResolvedElement(locator=locator, selector_used=desc, strategy=strategy)

        except ElementResolutionError:
            raise
        except Exception as exc:
            attempt_history.append(f"{desc} -> error: {str(exc)[:120]}")

    if saw_ambiguous:
        raise ElementResolutionError(
            failure_category="ambiguous_selector",
            message=(
                "Selector matched multiple elements and Echo refuses to guess an arbitrary match. "
                f"Attempts: {'; '.join(attempt_history)}"
            ),
            attempt_history=attempt_history,
        )

    raise ElementResolutionError(
        failure_category="element_not_found",
        message=(
            "Target element could not be found deterministically. "
            f"Attempts: {'; '.join(attempt_history)}"
        ),
        attempt_history=attempt_history,
    )


async def build_recovery_request(
    *,
    execution_id: str,
    workflow_id: str,
    workflow_version: int,
    step: WorkflowStep,
    permissions: PermissionPolicy,
    page: Page,
    failure_category: str,
    attempt_history: list[str],
) -> RecoveryRequest:
    """Create a typed Phase 3 RecoveryRequest payload on deterministic resolution failure."""
    try:
        sanitized_url, _ = sanitize_url(page.url)
    except Exception:
        sanitized_url = "about:blank"

    try:
        page_title = (await page.title())[:240] or None
    except Exception:
        page_title = None

    target_meta: ElementMetadata | None = None
    if step.target is not None:
        target_meta = ElementMetadata(
            tag_name=step.target.tag_name or "unknown",
            role=step.target.role,
            accessible_name=step.target.accessible_name,
            associated_label=step.target.associated_label,
            placeholder=step.target.placeholder,
            test_id=step.target.test_id,
            surrounding_context=step.target.semantic_context,
        )

    return RecoveryRequest(
        execution_id=execution_id,
        workflow_id=workflow_id,
        workflow_version=workflow_version,
        failed_step_id=step.id,
        original_intent=step.intent,
        target_metadata=target_meta,
        failure_category=failure_category,
        sanitized_page_url=sanitized_url,
        sanitized_page_title=page_title,
        permissions=permissions,
        attempt_history=attempt_history,
    )
