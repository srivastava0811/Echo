# Workflow JSON Specification (`1.0.0`)

Echo's workflow format (`backend/app/schemas/workflow.py`, exported to `shared/schemas/workflow_definition.schema.json`) is the authoritative declarative contract between AI workflow generation and deterministic Playwright execution.

## Core Top-Level Fields

- `schema_version`: Fixed `"1.0.0"`.
- `id`: Unique workflow identifier (`^[a-zA-Z0-9_-]{1,120}$`).
- `version`: Positive integer (`>= 1`), incremented when execution-relevant edits invalidate prior approval.
- `name`, `description`, `status`: Workflow metadata (`draft | validated | approved | rejected | active | archived`).
- `source_recording_id`, `entry_step`: Traceability back to the demonstration recording and explicit starting step ID.
- `inputs`: List of `WorkflowInputVariable` (`string | integer | number | boolean | enum`) with optional `default`, `original_value`, length/numeric bounds, `pattern`, and `detection_reason`.
- `outputs`: List of `WorkflowOutputDefinition` (`string | integer | number | boolean | object | array`) with optional `source_step_id`, `fields` extraction map, and `approved` flag.
- `permissions`: `PermissionPolicy` (`allowed_domains`, `allowed_origins`, `allow_external_navigation`, `require_consequential_action_approval`, `allow_data_extraction`, `approved_extraction_selectors`) assigned strictly by backend security policy.
- `settings`: `ExecutionSettings` (`browser`, `execution_mode`, bounded `timeout_ms` 500–120000, bounded `max_retries` 0–5, `self_healing`).
- `recovery_policy`: `RecoveryPolicy` controlling bounded recovery parameters.
- `trigger_preferences`, `reporting`, `monitoring`: Typed scheduling, reporting and monitoring preferences. Defaults do not authorize recurring execution; an enabled monitor requires separate authorization and schedule validation.
- `steps`: Ordered list of `WorkflowStep` (`navigate`, `click`, `fill`, `select`, `check`, `uncheck`, `radio`, `submit`, `scroll`, `wait`, `extract`, `set_variable`, `validate`).

## Cross-Field Integrity Rules

`WorkflowDefinition` enforces:
1. Unique `step.id`, `input.id`, and `output.id` values.
2. Valid `entry_step`, `next_step`, and `output.source_step_id` references.
3. Linear flow cycle & reachability detection terminating at `null` without cycles or unreachable steps.
4. Safe template expressions: only `{{inputs.<declared_variable_id>}}` is allowed; undeclared variable references and arbitrary JS/Python expressions are rejected.
5. Domain compliance: literal `navigate` URLs must use `http://` or `https://` and match `permissions.allowed_domains` unless `allow_external_navigation` is `true`.
6. Action-specific required fields (e.g., `navigate` requires `parameters.url`; `fill` requires `target` and `parameters.value`; `extract` requires `collection_selector` or `target`; `validate` requires `parameters.condition`).

Structured extraction also supports required fields, typed values, identity fields, source provenance and observed selector alternatives. The compiler verifies demonstrated evidence and action dependencies before approval; schema validity alone does not establish executable correctness.

See [the product catalog example](../shared/examples/product_catalog_search.workflow.json) for a reference instance and the [Demo Guide](DEMO_GUIDE.md) for the current recording-to-execution path.
