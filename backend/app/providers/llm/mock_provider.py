"""Deterministic mock LLM provider strictly for automated testing."""

from __future__ import annotations

import json
import time
from typing import Any, Callable, TypeVar

from pydantic import BaseModel

from app.providers.llm.base import (
    BaseLLMProvider,
    LLMProviderError,
    LLMRequest,
    LLMResponse,
    estimate_cost_usd,
)

OutputT = TypeVar("OutputT", bound=BaseModel)


class MockLLMProvider(BaseLLMProvider):
    """Deterministic mock provider for tests — never labeled as a live model result."""

    provider_name = "mock"
    is_mock = True

    def __init__(
        self,
        responder: Callable[[LLMRequest[Any]], BaseModel] | None = None,
        *,
        fail_with: LLMProviderError | None = None,
    ) -> None:
        self._responder = responder
        self._fail_with = fail_with
        self.call_count = 0

    async def generate_structured(
        self, request: LLMRequest[OutputT]
    ) -> LLMResponse[OutputT]:
        started = time.perf_counter()
        from app.engine.execution_budget import consume_ai_call
        consume_ai_call()
        self.call_count += 1

        if self._fail_with is not None:
            raise self._fail_with

        if self._responder is not None:
            result = self._responder(request)
            validated = request.output_schema.model_validate(result.model_dump())
        else:
            validated = self._default_response(request)

        duration_ms = max(1, int((time.perf_counter() - started) * 1000))
        in_tokens = max(50, len(request.user_prompt) // 4)
        out_tokens = max(40, len(validated.model_dump_json()) // 4)
        return LLMResponse(
            parsed=validated,
            model="mock-deterministic-v1",
            provider=self.provider_name,
            is_mock=True,
            duration_ms=duration_ms,
            input_tokens=in_tokens,
            output_tokens=out_tokens,
            estimated_cost_usd=estimate_cost_usd(in_tokens, out_tokens),
            cost_is_estimated=True,
            attempts=1,
        )

    def _default_response(self, request: LLMRequest[OutputT]) -> OutputT:
        schema_name = request.output_schema.__name__
        payload = _extract_json_block(request.user_prompt)

        if schema_name == "InterpretationResult":
            return request.output_schema.model_validate(
                _build_mock_interpretation(payload)
            )
        if schema_name == "WorkflowBuilderDraft":
            return request.output_schema.model_validate(
                _build_mock_workflow_draft(payload)
            )
        raise LLMProviderError(
            code="MOCK_UNSUPPORTED_SCHEMA",
            message=f"MockLLMProvider has no default responder for '{schema_name}'.",
        )


def _extract_json_block(prompt: str) -> dict[str, Any]:
    start = prompt.find("{")
    end = prompt.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return {}
    try:
        return json.loads(prompt[start : end + 1])
    except json.JSONDecodeError:
        return {}


def _build_mock_interpretation(payload: dict[str, Any]) -> dict[str, Any]:
    events = payload.get("events", [])
    recording_name = payload.get("recording_name", "Catalog Task")
    start_url = payload.get("start_url", "http://localhost:8080/")

    actions: list[dict[str, Any]] = []
    variables: list[dict[str, Any]] = []
    seen_vars: set[str] = set()

    for idx, evt in enumerate(events, start=1):
        evt_type = evt.get("type", "click")
        evt_id = evt.get("id", f"evt_{idx}")
        params = evt.get("parameters", {})
        el = evt.get("element") or {}
        el_id = el.get("element_id") or ""
        acc_name = el.get("accessible_name") or el.get("associated_label") or el_id

        if evt_type == "navigate":
            actions.append(
                {
                    "action_index": idx,
                    "action_type": "navigate",
                    "intent": f"Open {params.get('url') or evt.get('page_url', start_url)}",
                    "origin": "demonstrated",
                    "source_event_ids": [evt_id],
                    "target_description": "Browser address bar",
                    "value_or_parameter": params.get("url") or evt.get("page_url", start_url),
                    "variable_id": None,
                    "redundant": False,
                }
            )
        elif evt_type == "input":
            val = params.get("value", "")
            var_id = "product" if "search" in el_id or "search" in acc_name.lower() else "query"
            if var_id not in seen_vars:
                seen_vars.add(var_id)
                variables.append(
                    {
                        "id": var_id,
                        "name": "Product Name" if var_id == "product" else "Search Query",
                        "description": f"Input value for {acc_name or 'input field'}",
                        "type": "string",
                        "original_value": val,
                        "default_value": val,
                        "required": True,
                        "source_event_ids": [evt_id],
                        "detection_reason": "User typed a search/filter term into a text input.",
                    }
                )
            actions.append(
                {
                    "action_index": idx,
                    "action_type": "fill",
                    "intent": f"Enter value into {acc_name or 'input field'}",
                    "origin": "demonstrated",
                    "source_event_ids": [evt_id],
                    "target_description": acc_name or el_id or "text input",
                    "value_or_parameter": f"{{{{inputs.{var_id}}}}}",
                    "variable_id": var_id,
                    "redundant": False,
                }
            )
        elif evt_type == "select":
            selected_val = params.get("selected_value", "")
            var_id = "category" if "category" in el_id else "sort" if "sort" in el_id else "option"
            if var_id not in seen_vars:
                seen_vars.add(var_id)
                variables.append(
                    {
                        "id": var_id,
                        "name": var_id.title(),
                        "description": f"Selected option for {acc_name or el_id}",
                        "type": "string",
                        "original_value": selected_val,
                        "default_value": selected_val,
                        "required": True,
                        "source_event_ids": [evt_id],
                        "detection_reason": "User chose a dropdown option.",
                    }
                )
            actions.append(
                {
                    "action_index": idx,
                    "action_type": "select",
                    "intent": f"Select option in {acc_name or el_id or 'dropdown'}",
                    "origin": "demonstrated",
                    "source_event_ids": [evt_id],
                    "target_description": acc_name or el_id or "dropdown",
                    "value_or_parameter": f"{{{{inputs.{var_id}}}}}",
                    "variable_id": var_id,
                    "redundant": False,
                }
            )
        elif evt_type == "checkbox":
            actions.append(
                {
                    "action_index": idx,
                    "action_type": "check" if params.get("checked", True) else "uncheck",
                    "intent": f"Toggle checkbox {acc_name or el_id}",
                    "origin": "demonstrated",
                    "source_event_ids": [evt_id],
                    "target_description": acc_name or el_id or "checkbox",
                    "value_or_parameter": str(bool(params.get("checked", True))),
                    "variable_id": None,
                    "redundant": False,
                }
            )
        elif evt_type == "scroll":
            actions.append(
                {
                    "action_index": idx,
                    "action_type": "scroll",
                    "intent": "Scroll page results",
                    "origin": "demonstrated",
                    "source_event_ids": [evt_id],
                    "target_description": "Viewport",
                    "value_or_parameter": str(params.get("scroll_y", 300)),
                    "variable_id": None,
                    "redundant": False,
                }
            )
        else:
            actions.append(
                {
                    "action_index": idx,
                    "action_type": "click",
                    "intent": f"Click {acc_name or el.get('visible_text') or 'element'}",
                    "origin": "demonstrated",
                    "source_event_ids": [evt_id],
                    "target_description": acc_name or el.get("visible_text") or "button",
                    "value_or_parameter": None,
                    "variable_id": None,
                    "redundant": False,
                }
            )

    return {
        "task_objective": f"Automate '{recording_name}' starting at {start_url}.",
        "suggested_workflow_name": recording_name,
        "description": f"Generated workflow based on recorded interactions on {start_url}.",
        "actions": actions,
        "candidate_variables": variables,
        "expected_outcomes": [
            {
                "condition_type": "results_updated",
                "expected": "Catalog results reflect the applied query or filters.",
                "description": "Verify page results update after interaction.",
                "source_event_ids": [events[-1].get("id", "evt_1")] if events else [],
            }
        ],
        "candidate_outputs": [
            {
                "id": "products",
                "name": "Matching Products",
                "type": "array",
                "description": "Visible product cards returned by the catalog.",
                "collection_selector": ".product-card",
                "fields": {"name": ".product-title", "price": ".product-price"},
                "proposed_by_agent": True,
            }
        ],
        "warnings": [],
        "ambiguities": [],
        "unsupported_interactions": [],
        "proposed_additional_actions": [
            "Validate results updated and extract visible product cards."
        ],
    }


def _build_mock_workflow_draft(payload: dict[str, Any]) -> dict[str, Any]:
    interp = payload.get("interpretation", {})
    events = payload.get("events", [])
    event_by_id = {e.get("id"): e for e in events if e.get("id")}

    inputs = []
    for var in interp.get("candidate_variables", []):
        inputs.append(
            {
                "id": var["id"],
                "name": var["name"],
                "type": var.get("type", "string"),
                "description": var.get("description"),
                "required": var.get("required", True),
                "default": var.get("default_value"),
                "original_value": var.get("original_value"),
                "source_event_ids": var.get("source_event_ids", []),
                "detection_reason": var.get("detection_reason"),
            }
        )

    steps: list[dict[str, Any]] = []
    actions = [a for a in interp.get("actions", []) if not a.get("redundant")]
    for idx, act in enumerate(actions, start=1):
        step_id = f"step_{idx:03d}"
        src_ids = act.get("source_event_ids", [])
        src_evt = event_by_id.get(src_ids[0]) if src_ids else None
        act_type = act.get("action_type", "click")

        step: dict[str, Any] = {
            "id": step_id,
            "type": act_type,
            "name": act.get("intent", f"Step {idx}")[:120],
            "intent": act.get("intent", f"Perform {act_type}"),
            "parameters": {},
            "expected_outcomes": [],
            "requires_approval": False,
            "repeatable": act_type != "submit",
            "source_event_ids": src_ids,
            "next_step": None,
        }

        if act_type == "navigate":
            step["parameters"] = {"url": act.get("value_or_parameter") or payload.get("start_url", "http://localhost:8080/")}
        elif act_type == "fill":
            step["parameters"] = {"value": act.get("value_or_parameter") or ""}
        elif act_type == "select":
            step["parameters"] = {"option_value": act.get("value_or_parameter") or ""}
        elif act_type in ("check", "uncheck"):
            step["parameters"] = {"checked": act_type == "check"}
        elif act_type == "scroll":
            step["parameters"] = {"scroll_y": 300, "direction": "down"}

        if src_evt and src_evt.get("element"):
            el = src_evt["element"]
            selectors = src_evt.get("selectors") or el.get("selectors") or []
            if selectors:
                step["target"] = {
                    "role": el.get("role"),
                    "accessible_name": el.get("accessible_name"),
                    "tag_name": el.get("tag_name"),
                    "associated_label": el.get("associated_label"),
                    "placeholder": el.get("placeholder"),
                    "test_id": el.get("test_id"),
                    "selectors": selectors,
                    "semantic_context": el.get("surrounding_context"),
                }

        if step["type"] != "navigate" and step.get("target") is None:
            # Skip synthetic targetless non-navigate action in mock if no source element exists
            if step["type"] not in ("scroll", "wait", "validate", "extract"):
                continue

        steps.append(step)

    # Add deterministic validation + proposed extraction when candidate outputs exist
    outputs = []
    candidate_outputs = interp.get("candidate_outputs", [])
    if candidate_outputs:
        out = candidate_outputs[0]
        val_id = f"step_{len(steps) + 1:03d}"
        steps.append(
            {
                "id": val_id,
                "type": "validate",
                "name": "Verify catalog results updated",
                "intent": "Confirm visible results updated after search or filter action",
                "parameters": {"condition": "results_updated", "expected": "Showing"},
                "expected_outcomes": [
                    {
                        "type": "results_updated",
                        "expected": "Showing",
                        "timeout_ms": 5000,
                    }
                ],
                "requires_approval": False,
                "repeatable": True,
                "source_event_ids": [],
                "next_step": None,
            }
        )
        ext_id = f"step_{len(steps) + 1:03d}"
        outputs.append(
            {
                "id": out["id"],
                "name": out["name"],
                "type": out.get("type", "array"),
                "description": out.get("description"),
                "source_step_id": ext_id,
                "fields": out.get("fields"),
                "approved": True,
            }
        )
        steps.append(
            {
                "id": ext_id,
                "type": "extract",
                "name": f"Extract {out['name']}",
                "intent": "Extract structured visible records from the updated results",
                "parameters": {
                    "output_key": out["id"],
                    "collection_selector": out.get("collection_selector") or ".product-card",
                    "fields": out.get("fields") or {"name": ".product-title", "price": ".product-price"},
                    "max_items": 20,
                },
                "expected_outcomes": [],
                "requires_approval": True,
                "repeatable": True,
                "source_event_ids": [],
                "next_step": None,
            }
        )

    for i in range(len(steps) - 1):
        steps[i]["next_step"] = steps[i + 1]["id"]
    if steps:
        steps[-1]["next_step"] = None

    return {
        "name": interp.get("suggested_workflow_name", "Generated Workflow"),
        "description": interp.get("description", "Automated browser workflow."),
        "inputs": inputs,
        "outputs": outputs,
        "steps": steps,
        "warnings": interp.get("warnings", []),
        "notes": interp.get("proposed_additional_actions", []),
    }
