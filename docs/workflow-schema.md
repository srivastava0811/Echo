# Workflow JSON Specification (`1.0.0`)

Echo's workflow format (`backend/app/schemas/workflow.py`, exported to `shared/schemas/workflow_definition.schema.json`) is the authoritative declarative contract between future workflow generation (Phase 2) and deterministic Playwright execution (Phase 3).

## Core Top-Level Fields

- `schema_version`: Fixed `"1.0.0"`.
- `id`: Unique workflow identifier (`^[a-zA-Z0-9_-]{1,120}$`).
- `version`: Positive integer (`>= 1`).
- `name`, `description`, `status`: Workflow metadata (`draft | validated | active | archived`).
- `inputs`: List of `WorkflowInputVariable` (`string | number | boolean | enum`).
- `outputs`: List of `WorkflowOutputDefinition` optionally referencing `source_step_id`.
- `permissions`: `PermissionPolicy` (`allowed_domains`, `allow_external_navigation`, `require_consequential_action_approval`). Wildcards (`*`) and full URLs are forbidden in `allowed_domains`.
- `settings`: `ExecutionSettings` (`browser`, `execution_mode`, bounded `timeout_ms` 500–120000, bounded `max_retries` 0–5, `self_healing`).
- `recovery_policy`: `RecoveryPolicy` controlling Tier 1 deterministic, Tier 2 semantic, and Tier 3 agentic fallback bounds.
- `steps`: Ordered list of `WorkflowStep` (`navigate`, `click`, `fill`, `select`, `check`, `uncheck`, `radio`, `submit`, `scroll`, `wait`, `extract`).

## Cross-Field Integrity Rules

`WorkflowDefinition` enforces:
1. Unique `step.id`, `input.id`, and `output.id` values.
2. All `next_step` and `output.source_step_id` references point to existing step IDs.
3. Linear flow cycle & reachability detection: when `next_step` chaining is used, traversal from `steps[0]` must terminate at `null` without cycles or unreachable steps.
4. Safe template expressions: only `{{inputs.<declared_variable_id>}}` is allowed; undeclared variable references and arbitrary JS/Python expressions are rejected.
5. Domain compliance: literal `navigate` URLs must use `http://` or `https://` and match `permissions.allowed_domains` unless `allow_external_navigation` is explicitly `true`.
6. Action-specific required fields (e.g., `navigate` requires `parameters.url`; `fill` requires `target` and `parameters.value`).

See `shared/examples/product_catalog_search.workflow.json` for a validated reference instance.
