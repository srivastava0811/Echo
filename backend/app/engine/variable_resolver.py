"""Deterministic workflow input validation and restricted template substitution."""

from __future__ import annotations

import re
from typing import Any

from app.core.exceptions import AppError
from app.schemas.action import ActionParameters
from app.schemas.variable import VariableType, WorkflowInputVariable

_TEMPLATE_RE = re.compile(r"\{\{(.*?)\}\}")
_VALID_INPUT_REF_RE = re.compile(r"^\s*inputs\.([a-zA-Z_][a-zA-Z0-9_]{0,63})\s*$")
_VALID_VAR_REF_RE = re.compile(r"^\s*vars\.([a-zA-Z_][a-zA-Z0-9_]{0,63})\s*$")
_SCRIPT_TAG_RE = re.compile(r"<\s*script\b", re.IGNORECASE)
_UNSAFE_SCHEMES = ("javascript:", "data:text/html", "vbscript:", "file:")


class VariableResolver:
    """Validates workflow inputs against schema constraints and resolves {{inputs.*}}."""

    @staticmethod
    def validate_and_resolve_inputs(
        declared_inputs: list[WorkflowInputVariable],
        supplied_inputs: dict[str, Any],
    ) -> dict[str, str | int | float | bool]:
        """Validate supplied values, apply defaults, enforce bounds/types, and return sanitized inputs."""
        declared_map = {var.id: var for var in declared_inputs}

        unknown_keys = sorted(set(supplied_inputs.keys()) - set(declared_map.keys()))
        if unknown_keys:
            raise AppError(
                code="INPUT_VALIDATION_ERROR",
                message=f"Unknown workflow input(s): {', '.join(unknown_keys)}.",
                status_code=422,
            )

        resolved: dict[str, str | int | float | bool] = {}
        errors: list[str] = []

        for var in declared_inputs:
            if var.id in supplied_inputs and supplied_inputs[var.id] is not None:
                raw_val = supplied_inputs[var.id]
            elif var.default is not None:
                raw_val = var.default
            elif not var.required:
                continue
            else:
                errors.append(f"Missing required input '{var.name}' ({var.id}).")
                continue

            err = VariableResolver._validate_single_value(var, raw_val)
            if err is not None:
                errors.append(err)
                continue

            resolved[var.id] = raw_val

        if errors:
            raise AppError(
                code="INPUT_VALIDATION_ERROR",
                message=" ".join(errors),
                status_code=422,
                details={"errors": errors},
            )

        return resolved

    @staticmethod
    def _validate_single_value(var: WorkflowInputVariable, val: Any) -> str | None:
        if var.type == VariableType.STRING:
            if not isinstance(val, str):
                return f"Input '{var.id}' must be a string."
            if _SCRIPT_TAG_RE.search(val):
                return f"Input '{var.id}' contains disallowed script content."
            if var.min_length is not None and len(val) < var.min_length:
                return f"Input '{var.id}' must be at least {var.min_length} characters."
            if var.max_length is not None and len(val) > var.max_length:
                return f"Input '{var.id}' exceeds maximum length {var.max_length}."
            if var.pattern is not None and not re.search(var.pattern, val):
                return f"Input '{var.id}' does not match required pattern."
        elif var.type == VariableType.INTEGER:
            if isinstance(val, bool) or not isinstance(val, int):
                return f"Input '{var.id}' must be an integer."
            if var.min_value is not None and val < var.min_value:
                return f"Input '{var.id}' must be >= {var.min_value}."
            if var.max_value is not None and val > var.max_value:
                return f"Input '{var.id}' must be <= {var.max_value}."
        elif var.type == VariableType.NUMBER:
            if isinstance(val, bool) or not isinstance(val, (int, float)):
                return f"Input '{var.id}' must be a number."
            if var.min_value is not None and float(val) < var.min_value:
                return f"Input '{var.id}' must be >= {var.min_value}."
            if var.max_value is not None and float(val) > var.max_value:
                return f"Input '{var.id}' must be <= {var.max_value}."
        elif var.type == VariableType.BOOLEAN:
            if not isinstance(val, bool):
                return f"Input '{var.id}' must be a boolean."
        elif var.type == VariableType.ENUM:
            if not isinstance(val, str):
                return f"Input '{var.id}' must be a string option."
            allowed = var.enum_values or []
            if val not in allowed:
                return f"Input '{var.id}' must be one of: {', '.join(allowed)}."
        return None

    @staticmethod
    def resolve_string(
        template: str,
        resolved_inputs: dict[str, str | int | float | bool],
        runtime_vars: dict[str, str | int | float | bool] | None = None,
    ) -> str:
        """Substitute {{inputs.<id>}} / {{vars.<id>}} deterministically without eval."""
        runtime = runtime_vars or {}

        def _replace(match: re.Match[str]) -> str:
            expr = match.group(1)
            in_m = _VALID_INPUT_REF_RE.match(expr)
            if in_m:
                key = in_m.group(1)
                if key not in resolved_inputs:
                    raise AppError(
                        code="UNRESOLVED_VARIABLE",
                        message=f"Input variable '{key}' has no resolved value.",
                        status_code=422,
                    )
                val = resolved_inputs[key]
                return "true" if val is True else "false" if val is False else str(val)

            var_m = _VALID_VAR_REF_RE.match(expr)
            if var_m:
                key = var_m.group(1)
                if key not in runtime:
                    raise AppError(
                        code="UNRESOLVED_VARIABLE",
                        message=f"Runtime variable '{key}' has no resolved value.",
                        status_code=422,
                    )
                val = runtime[key]
                return "true" if val is True else "false" if val is False else str(val)

            raise AppError(
                code="UNSUPPORTED_TEMPLATE_EXPRESSION",
                message=f"Unsupported template expression '{{{{{expr}}}}}'.",
                status_code=422,
            )

        output = _TEMPLATE_RE.sub(_replace, template)
        if "{{" in output or "}}" in output:
            raise AppError(
                code="UNRESOLVED_VARIABLE",
                message="Unresolved template delimiter remained after variable substitution.",
                status_code=422,
            )
        return output

    @staticmethod
    def resolve_parameters(
        params: ActionParameters,
        resolved_inputs: dict[str, str | int | float | bool],
        runtime_vars: dict[str, str | int | float | bool] | None = None,
    ) -> ActionParameters:
        """Resolve all template strings inside ActionParameters and re-validate safely."""
        data = params.model_dump()
        for field_name in ("url", "value", "option_value", "option_label", "expected"):
            raw = data.get(field_name)
            if isinstance(raw, str) and "{{" in raw:
                resolved_val = VariableResolver.resolve_string(
                    raw, resolved_inputs, runtime_vars
                )
                if field_name == "url":
                    lowered = resolved_val.strip().lower()
                    if any(lowered.startswith(scheme) for scheme in _UNSAFE_SCHEMES):
                        raise AppError(
                            code="SECURITY_POLICY_VIOLATION",
                            message="Resolved URL uses a disallowed scheme.",
                            status_code=403,
                        )
                data[field_name] = resolved_val

        return ActionParameters.model_validate(data)
