"""Failure classification, hard rejection rules, and candidate validation for Phase 3 recovery."""

from __future__ import annotations

from urllib.parse import urlparse

from playwright.async_api import Locator, Page

from app.schemas.action import WorkflowActionType
from app.schemas.recovery import CandidateElement, FailureClass
from app.schemas.workflow import WorkflowStep
from app.utils.urls import normalize_origin


_TEXT_INPUT_ACTIONS = {WorkflowActionType.FILL}
_SELECT_ACTIONS = {WorkflowActionType.SELECT}
_CHECK_ACTIONS = {WorkflowActionType.CHECK, WorkflowActionType.UNCHECK, WorkflowActionType.RADIO}
_CLICK_OR_SUBMIT_ACTIONS = {WorkflowActionType.CLICK, WorkflowActionType.SUBMIT}


def classify_failure(failure_category: str, error_message: str = "") -> FailureClass:
    """Map raw execution error categories into strict FailureClass values."""
    cat = failure_category.strip().lower()
    msg = error_message.strip().lower()

    if "unauthorized" in cat or "origin_denied" in cat or "unauthorized origin" in msg:
        return FailureClass.UNAUTHORIZED_NAVIGATION
    if "permission" in cat or "forbidden" in cat or "policy" in cat:
        return FailureClass.PERMISSION_VIOLATION
    if "ambiguous" in cat or "ambiguous" in msg:
        return FailureClass.AMBIGUOUS_ELEMENT
    if "disabled" in cat or "not_interactable" in cat or "not enabled" in msg:
        return FailureClass.ELEMENT_NOT_INTERACTABLE
    if "not_visible" in cat or "hidden" in msg:
        return FailureClass.ELEMENT_NOT_VISIBLE
    if "outcome_validation" in cat or "outcome" in cat:
        return FailureClass.OUTCOME_VALIDATION_FAILED
    if "timeout" in cat and ("goto" in msg or "navigation" in msg):
        return FailureClass.NAVIGATION_TIMEOUT
    if "net::" in msg or "network" in cat:
        return FailureClass.NETWORK_FAILURE
    if "browser" in cat and ("closed" in msg or "terminated" in msg):
        return FailureClass.BROWSER_TERMINATION
    if "extract" in cat or "missing_extracted" in cat:
        return FailureClass.MISSING_EXTRACTED_DATA
    if cat in ("element_not_found", "missing_selectors", "browser_action_error"):
        return FailureClass.ELEMENT_NOT_FOUND
    return FailureClass.UNEXPECTED_PAGE_STATE


def is_recoverable_failure(failure_class: FailureClass) -> bool:
    """Only attempt element recovery on safe, non-security element/state failures."""
    return failure_class in (
        FailureClass.ELEMENT_NOT_FOUND,
        FailureClass.AMBIGUOUS_ELEMENT,
        FailureClass.ELEMENT_NOT_VISIBLE,
        FailureClass.ELEMENT_NOT_INTERACTABLE,
    )


def build_playwright_locator(page: Page, strategy: str, value: str) -> Locator:
    """Translate a supported locator strategy and value into a Playwright Locator."""
    if strategy == "test_id":
        return page.get_by_test_id(value)
    if strategy == "role":
        if ":" in value:
            role_part, name_part = value.split(":", 1)
            role_clean = role_part.strip()
            name_clean = name_part.strip()
            if role_clean and name_clean:
                return page.get_by_role(role_clean, name=name_clean, exact=True)
            if role_clean:
                return page.get_by_role(role_clean)
        return page.get_by_role(value.strip())
    if strategy == "label":
        return page.get_by_label(value, exact=True)
    if strategy == "placeholder":
        return page.get_by_placeholder(value, exact=True)
    if strategy == "text":
        return page.get_by_text(value, exact=True)
    return page.locator(value)


def is_action_compatible_with_candidate(
    action_type: WorkflowActionType, candidate: CandidateElement
) -> tuple[bool, str | None]:
    """Hard rejection rules ensuring candidate HTML tag/type matches intended action."""
    if not candidate.visible:
        return False, "candidate element is hidden"
    if not candidate.enabled:
        return False, "candidate element is disabled"

    tag = candidate.tag_name.lower()
    role = (candidate.role or "").lower()
    input_type = (candidate.input_type or "").lower()

    if input_type == "password" or input_type == "hidden":
        return False, "sensitive or hidden input type excluded"

    if action_type in _TEXT_INPUT_ACTIONS:
        is_text = (
            tag == "textarea"
            or (tag == "input" and input_type in ("", "text", "search", "email", "url", "number", "tel"))
            or role in ("textbox", "searchbox", "combobox")
        )
        if not is_text:
            return False, f"tag <{tag}> / role '{role}' is incompatible with fill action"
        return True, None

    if action_type in _SELECT_ACTIONS:
        if tag != "select" and role not in ("combobox", "listbox"):
            return False, f"tag <{tag}> is incompatible with select action"
        return True, None

    if action_type in _CHECK_ACTIONS:
        is_check = (
            (tag == "input" and input_type in ("checkbox", "radio"))
            or role in ("checkbox", "radio", "switch")
        )
        if not is_check:
            return False, f"tag <{tag}> / type '{input_type}' is incompatible with check/radio action"
        return True, None

    if action_type in _CLICK_OR_SUBMIT_ACTIONS:
        is_clickable = (
            tag in ("button", "a", "summary", "label")
            or (tag == "input" and input_type in ("submit", "button", "reset", "image"))
            or role in ("button", "link", "menuitem", "tab")
        )
        if not is_clickable:
            return False, f"tag <{tag}> / role '{role}' is not a clickable control"
        return True, None

    return True, None


async def validate_candidate_eligibility(
    page: Page,
    candidate: CandidateElement,
    step: WorkflowStep,
    *,
    allowed_origins: set[str],
    timeout_ms: int = 2500,
) -> tuple[bool, Locator | None, str | None]:
    """Independently verify candidate uniqueness, visibility, enabled state, compatibility, and origin."""
    parsed = urlparse(page.url or "")
    if not parsed.scheme or not parsed.netloc:
        return False, None, "Current page has no valid origin"
    current_origin = normalize_origin(f"{parsed.scheme}://{parsed.netloc}")
    if current_origin not in allowed_origins:
        return False, None, f"Origin '{current_origin}' is outside authorized workflow scope"

    compatible, reason = is_action_compatible_with_candidate(step.type, candidate)
    if not compatible:
        return False, None, reason

    try:
        locator = build_playwright_locator(page, candidate.locator_strategy, candidate.locator_value)
        count = await locator.count()
        if count == 0:
            return False, None, "Proposed locator matched 0 elements on the current page"
        if count > 1:
            return False, None, f"Proposed locator is ambiguous ({count} matches)"
        await locator.wait_for(state="visible", timeout=min(timeout_ms, 2500))
        if not await locator.is_enabled():
            return False, None, "Proposed target element is disabled"
        return True, locator, None
    except Exception as exc:
        return False, None, f"Validation failed: {str(exc)[:180]}"
