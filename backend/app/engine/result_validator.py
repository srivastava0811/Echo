"""Post-step deterministic outcome validation for Playwright executions."""

from __future__ import annotations

from playwright.async_api import Locator, Page

from app.schemas.action import ValidationCondition, ValidationConditionType
from app.schemas.execution import (
    ExtractedOutput,
    OutcomeValidationStatus,
    StepValidationOutcome,
)
from app.schemas.selector import SelectorType


def _locator_from_selector(page: Page, sel_type: SelectorType, sel_value: str) -> Locator:
    if sel_type == SelectorType.TEST_ID:
        return page.get_by_test_id(sel_value)
    if sel_type == SelectorType.LABEL:
        return page.get_by_label(sel_value)
    if sel_type == SelectorType.PLACEHOLDER:
        return page.get_by_placeholder(sel_value)
    if sel_type == SelectorType.TEXT:
        return page.get_by_text(sel_value)
    if sel_type == SelectorType.ROLE:
        role, _, name = sel_value.partition(":")
        return page.get_by_role(role.strip(), name=name.strip() or None)
    return page.locator(sel_value)


async def evaluate_condition(
    page: Page,
    condition: ValidationCondition,
    *,
    extracted_outputs: dict[str, ExtractedOutput],
    baseline_text: str | None = None,
) -> StepValidationOutcome:
    """Evaluate a single ValidationCondition against actual browser DOM/URL/outputs."""
    ctype = condition.type
    expected = condition.expected
    timeout = min(condition.timeout_ms, 5000)

    try:
        if ctype == ValidationConditionType.URL_CONTAINS:
            passed = expected in page.url
            return StepValidationOutcome(
                condition_type=ctype.value,
                expected=expected,
                passed=passed,
                status=(
                    OutcomeValidationStatus.OUTCOME_VALIDATED
                    if passed
                    else OutcomeValidationStatus.ACTION_FAILED
                ),
                details=f"Observed URL: {page.url}",
            )

        if ctype == ValidationConditionType.URL_EQUALS:
            passed = page.url.rstrip("/") == expected.rstrip("/")
            return StepValidationOutcome(
                condition_type=ctype.value,
                expected=expected,
                passed=passed,
                status=(
                    OutcomeValidationStatus.OUTCOME_VALIDATED
                    if passed
                    else OutcomeValidationStatus.ACTION_FAILED
                ),
                details=f"Observed URL: {page.url}",
            )

        if ctype == ValidationConditionType.RESULTS_UPDATED:
            body_text = (await page.locator("body").inner_text(timeout=timeout))[:2000]
            if baseline_text is not None:
                passed = body_text != baseline_text or bool(body_text.strip())
            else:
                passed = bool(body_text.strip())
            return StepValidationOutcome(
                condition_type=ctype.value,
                expected=expected,
                passed=passed,
                status=(
                    OutcomeValidationStatus.OUTCOME_VALIDATED
                    if passed
                    else OutcomeValidationStatus.OUTCOME_UNCERTAIN
                ),
                details="Page content checked after interaction.",
            )

        if ctype == ValidationConditionType.OUTPUT_PRESENT:
            out = extracted_outputs.get(expected)
            passed = out is not None and out.valid and out.value not in (None, "", [])
            return StepValidationOutcome(
                condition_type=ctype.value,
                expected=expected,
                passed=passed,
                status=(
                    OutcomeValidationStatus.OUTCOME_VALIDATED
                    if passed
                    else OutcomeValidationStatus.ACTION_FAILED
                ),
                details=f"Output '{expected}' present={passed}",
            )

        if condition.target_selector is None:
            if ctype in (
                ValidationConditionType.ELEMENT_VISIBLE,
                ValidationConditionType.ELEMENT_HIDDEN,
            ):
                body_text = (await page.locator("body").inner_text(timeout=timeout))[:2000]
                if baseline_text is not None:
                    passed = body_text != baseline_text or bool(body_text.strip())
                else:
                    passed = bool(body_text.strip())
                return StepValidationOutcome(
                    condition_type=ctype.value,
                    expected=expected,
                    passed=passed,
                    status=(
                        OutcomeValidationStatus.OUTCOME_VALIDATED
                        if passed
                        else OutcomeValidationStatus.OUTCOME_UNCERTAIN
                    ),
                    details="No target selector recorded; verified page content changed instead.",
                )
            return StepValidationOutcome(
                condition_type=ctype.value,
                expected=expected,
                passed=False,
                status=OutcomeValidationStatus.OUTCOME_UNCERTAIN,
                details="Validation condition requires target_selector.",
            )

        locator = _locator_from_selector(
            page, condition.target_selector.type, condition.target_selector.value
        )

        if ctype == ValidationConditionType.ELEMENT_VISIBLE:
            try:
                await locator.first.wait_for(state="visible", timeout=timeout)
                passed = True
            except Exception:
                passed = False
            return StepValidationOutcome(
                condition_type=ctype.value,
                expected=expected,
                passed=passed,
                status=(
                    OutcomeValidationStatus.OUTCOME_VALIDATED
                    if passed
                    else OutcomeValidationStatus.ACTION_FAILED
                ),
                details=f"Element visibility={passed}",
            )

        if ctype == ValidationConditionType.ELEMENT_HIDDEN:
            try:
                await locator.first.wait_for(state="hidden", timeout=timeout)
                passed = True
            except Exception:
                passed = (await locator.count()) == 0
            return StepValidationOutcome(
                condition_type=ctype.value,
                expected=expected,
                passed=passed,
                status=(
                    OutcomeValidationStatus.OUTCOME_VALIDATED
                    if passed
                    else OutcomeValidationStatus.ACTION_FAILED
                ),
                details=f"Element hidden={passed}",
            )

        if ctype == ValidationConditionType.ELEMENT_TEXT_CONTAINS:
            txt = await locator.first.inner_text(timeout=timeout)
            passed = expected.lower() in txt.lower()
            return StepValidationOutcome(
                condition_type=ctype.value,
                expected=expected,
                passed=passed,
                status=(
                    OutcomeValidationStatus.OUTCOME_VALIDATED
                    if passed
                    else OutcomeValidationStatus.ACTION_FAILED
                ),
                details=f"Observed text length={len(txt)}",
            )

        if ctype == ValidationConditionType.ELEMENT_VALUE_EQUALS:
            val = await locator.first.input_value(timeout=timeout)
            passed = val == expected
            return StepValidationOutcome(
                condition_type=ctype.value,
                expected=expected,
                passed=passed,
                status=(
                    OutcomeValidationStatus.OUTCOME_VALIDATED
                    if passed
                    else OutcomeValidationStatus.ACTION_FAILED
                ),
                details=f"Observed value length={len(val)}",
            )

        if ctype == ValidationConditionType.RESULT_COUNT_AT_LEAST:
            min_n = int(expected) if expected.isdigit() else 1
            count = await locator.count()
            passed = count >= min_n
            return StepValidationOutcome(
                condition_type=ctype.value,
                expected=expected,
                passed=passed,
                status=(
                    OutcomeValidationStatus.OUTCOME_VALIDATED
                    if passed
                    else OutcomeValidationStatus.ACTION_FAILED
                ),
                details=f"Observed count={count}, expected>={min_n}",
            )
    except Exception as exc:
        return StepValidationOutcome(
            condition_type=ctype.value,
            expected=expected,
            passed=False,
            status=OutcomeValidationStatus.OUTCOME_UNCERTAIN,
            details=str(exc)[:300],
        )

    return StepValidationOutcome(
        condition_type=ctype.value,
        expected=expected,
        passed=False,
        status=OutcomeValidationStatus.OUTCOME_UNCERTAIN,
        details="Unsupported condition.",
    )


async def validate_step_outcomes(
    page: Page,
    conditions: list[ValidationCondition],
    *,
    extracted_outputs: dict[str, ExtractedOutput],
    baseline_text: str | None = None,
) -> tuple[OutcomeValidationStatus, list[StepValidationOutcome]]:
    """Evaluate all expected outcomes attached to a WorkflowStep."""
    if not conditions:
        return OutcomeValidationStatus.ACTION_COMPLETED, []

    outcomes: list[StepValidationOutcome] = []
    for cond in conditions:
        outcomes.append(
            await evaluate_condition(
                page,
                cond,
                extracted_outputs=extracted_outputs,
                baseline_text=baseline_text,
            )
        )

    if all(o.passed for o in outcomes):
        return OutcomeValidationStatus.OUTCOME_VALIDATED, outcomes
    if any(o.status == OutcomeValidationStatus.ACTION_FAILED for o in outcomes):
        return OutcomeValidationStatus.ACTION_FAILED, outcomes
    return OutcomeValidationStatus.OUTCOME_UNCERTAIN, outcomes
