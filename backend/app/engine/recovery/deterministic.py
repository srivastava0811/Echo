"""Tier 1 Deterministic Recovery: verified repair reuse and extended deterministic locators."""

from __future__ import annotations

from datetime import datetime, timezone

from playwright.async_api import Page

from app.database.phase3_repository import SQLiteRecoveryRepository
from app.engine.element_resolver import ResolvedElement, resolve_target_element
from app.engine.recovery.validation import validate_candidate_eligibility
from app.schemas.recovery import CandidateElement
from app.schemas.selector import SelectorType
from app.schemas.workflow import WorkflowDefinition, WorkflowStep


async def attempt_deterministic_recovery(
    page: Page,
    workflow: WorkflowDefinition,
    step: WorkflowStep,
    *,
    allowed_origins: set[str],
    recovery_repo: SQLiteRecoveryRepository | None = None,
) -> tuple[ResolvedElement | None, str, str | None, str | None]:
    """Try persisted verified repairs and relaxed deterministic locators without calling AI.

    Returns (resolved_element, explanation, strategy_detail, repair_id_reused).
    """
    attempts: list[str] = []

    # 1. Check previously verified repairs for this exact workflow version & step
    if recovery_repo is not None:
        repairs = recovery_repo.find_verified_repairs(
            workflow.id, workflow.version, step.id
        )
        for repair in repairs:
            synthetic = CandidateElement(
                candidate_id=f"repair_{repair.id}",
                tag_name=(step.target.tag_name if step.target and step.target.tag_name else "button"),
                role=step.target.role if step.target else None,
                accessible_name=step.target.accessible_name if step.target else None,
                locator_strategy=repair.replacement_strategy
                if repair.replacement_strategy in ("test_id", "role", "label", "placeholder", "text", "css")
                else "css",
                locator_value=repair.replacement_value,
            )
            ok, locator, reason = await validate_candidate_eligibility(
                page,
                synthetic,
                step,
                allowed_origins=allowed_origins,
                timeout_ms=workflow.settings.timeout_ms,
            )
            if ok and locator is not None:
                recovery_repo.touch_verified_repair(repair.id, datetime.now(timezone.utc))
                desc = f"{repair.replacement_strategy}={repair.replacement_value}"
                return (
                    ResolvedElement(locator=locator, selector_used=desc, strategy="verified_repair"),
                    f"Revalidated previously verified repair ({desc}).",
                    desc,
                    repair.id,
                )
            attempts.append(f"verified_repair({repair.replacement_value}) -> {reason}")

    # 2. Retry target alternative selectors with fresh wait + relaxed text/role matching
    if step.target is not None:
        try:
            resolved = await resolve_target_element(
                page,
                step.target,
                require_enabled=True,
                timeout_ms=min(workflow.settings.timeout_ms, 3000),
            )
            return (
                resolved,
                f"Resolved via deterministic alternative locator ({resolved.selector_used}).",
                resolved.selector_used,
                None,
            )
        except Exception as exc:
            attempts.append(f"alt_selectors -> {str(exc)[:120]}")

        # Non-exact case-insensitive label/role/placeholder check if unique
        soft_checks: list[tuple[str, str]] = []
        if step.target.role and step.target.accessible_name:
            soft_checks.append(("role_ci", f"{step.target.role}:{step.target.accessible_name}"))
        if step.target.associated_label:
            soft_checks.append(("label_ci", step.target.associated_label))
        if step.target.placeholder:
            soft_checks.append(("placeholder_ci", step.target.placeholder))
        for sel in step.target.selectors:
            if sel.type == SelectorType.TEXT:
                soft_checks.append(("text_ci", sel.value))

        for kind, val in soft_checks:
            try:
                if kind == "role_ci":
                    role_p, name_p = val.split(":", 1)
                    loc = page.get_by_role(role_p, name=name_p, exact=False)
                elif kind == "label_ci":
                    loc = page.get_by_label(val, exact=False)
                elif kind == "placeholder_ci":
                    loc = page.get_by_placeholder(val, exact=False)
                else:
                    loc = page.get_by_text(val, exact=False)

                if await loc.count() == 1:
                    await loc.wait_for(state="visible", timeout=2000)
                    if await loc.is_enabled():
                        desc = f"{kind}={val}"
                        return (
                            ResolvedElement(locator=loc, selector_used=desc, strategy=kind),
                            f"Resolved via deterministic case-insensitive match ({desc}).",
                            desc,
                            None,
                        )
            except Exception as exc:
                attempts.append(f"{kind} -> {str(exc)[:80]}")

    return (
        None,
        f"Deterministic recovery exhausted ({'; '.join(attempts) or 'no alternative locators matched'}).",
        None,
        None,
    )
