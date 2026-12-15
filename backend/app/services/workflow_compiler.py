"""Evidence-based checks for a linear workflow; no model calls or speculative sorting."""
from app.schemas.workflow import CompilerDiagnostic, WorkflowDefinition, WorkflowValidationResult
from app.schemas.action import ValidationCondition
from app.schemas.selector import ElementSelector


def linear_steps(workflow: WorkflowDefinition):
    if not any(s.next_step for s in workflow.steps):
        return workflow.steps
    by_id = {s.id: s for s in workflow.steps}
    result = []
    current = workflow.entry_step
    while current:
        result.append(by_id[current])
        current = by_id[current].next_step
    return result


def rechain(steps):
    for i, step in enumerate(steps):
        step.next_step = steps[i + 1].id if i + 1 < len(steps) else None


def compile_workflow(workflow: WorkflowDefinition, *, correct_order: bool = False):
    workflow = workflow.model_copy(deep=True)
    steps = linear_steps(workflow)
    diagnostics = []

    def add(category, severity, message, step=None, evidence=None):
        diagnostics.append(CompilerDiagnostic(category=category, severity=severity,
            message=message, step_id=step.id if step else None, evidence=evidence or []))

    event_order = workflow.metadata.recording_event_order if workflow.metadata else []
    for note in workflow.metadata.assembly_corrections if workflow.metadata else []:
        add("assembly_correction", "info", note)
    if not any(s.next_step for s in workflow.steps) and workflow.entry_step != workflow.steps[0].id:
        add("invalid_dependency", "error", "Without explicit next-step links, the entry must be the first action.")
    positions = {eid: i for i, eid in enumerate(event_order)}
    # Only a complete, one-to-one demonstrated sequence can be safely sorted.
    linked = [s.source_event_ids[0] for s in steps if len(s.source_event_ids) == 1]
    if (correct_order and len(linked) == len(steps) and len(set(linked)) == len(linked)
            and all(e in positions for e in linked)):
        ordered = sorted(steps, key=lambda s: positions[s.source_event_ids[0]])
        if [s.id for s in ordered] != [s.id for s in steps]:
            steps = ordered
            rechain(steps)
            workflow.steps = steps
            workflow.entry_step = steps[0].id
            add("ordering_correction", "info", "Restored the demonstrated action sequence.", evidence=linked)

    step_positions = {s.id: i for i, s in enumerate(steps)}
    last_event = -1
    navigated = False
    producers = {}
    for i, step in enumerate(steps):
        for dependency in step.depends_on:
            if dependency not in step_positions or step_positions[dependency] >= i:
                add("invalid_dependency", "error", "A required step must run earlier: " + dependency, step)
        refs = [positions[e] for e in step.source_event_ids if e in positions]
        if positions and any(e not in positions for e in step.source_event_ids):
            add("recording_evidence", "error", "A source event is absent from the recording.", step, step.source_event_ids)
        if refs and step.type.value not in {"validate", "wait", "set_variable"}:
            if min(refs) < last_event:
                add("incorrect_action_ordering", "error", "This step precedes an earlier demonstrated action. Review the page state before approving.", step, step.source_event_ids)
            last_event = max(last_event, max(refs))
        if step.type.value == "navigate":
            navigated = True
        elif step.type.value not in {"set_variable", "wait"} and not navigated:
            add("missing_precondition", "error", "Navigate to the authorized page before using its content.", step)
        if step.objective_critical and not step.expected_outcomes and step.type.value != "extract":
            add("missing_expected_outcome", "error", "This critical action needs an observable expected result.", step)
        elif not step.expected_outcomes and step.type.value in {"click", "submit"}:
            add("missing_expected_outcome", "warning", "No independent result check is configured for this action.", step)
        conditions = [*step.preconditions, *step.expected_outcomes]
        if step.type.value == "validate" and step.parameters.condition:
            target = step.target.selectors[0] if step.target and step.target.selectors else None
            if target is None and step.parameters.collection_selector:
                target = ElementSelector(type="css", value=step.parameters.collection_selector)
            conditions.append(ValidationCondition(type=step.parameters.condition,
                expected=step.parameters.expected or (str(step.parameters.min_count) if step.parameters.min_count is not None else "true"),
                target_selector=target))
        for cond in conditions:
            if cond.type.value.startswith("element_") and cond.target_selector is None:
                add("missing_expected_outcome", "error", "An element check requires a specific target.", step)
            if cond.type.value == "output_present" and cond.expected not in producers and not (
                    cond not in step.preconditions and step.type.value == "extract" and cond.expected == step.parameters.output_key):
                add("invalid_dependency", "error", "This output is checked before it is produced: " + cond.expected, step)
            if cond.type.value == "results_updated":
                add("weak_expected_outcome", "warning", "Content change alone does not prove the task objective; use a specific result check.", step)
                if step.type.value == "validate":
                    add("missing_precondition", "error", "A standalone content-change check has no earlier action baseline. Attach a specific expected result to the interaction it verifies.", step)
        if step.type.value == "extract":
            key = step.parameters.output_key
            if key in producers:
                add("ambiguous_output", "error", "Multiple steps overwrite the same output.", step)
            producers[key] = step.id
            if step.parameters.fields and not step.parameters.collection_selector:
                add("ambiguous_extraction_target", "error", "Relative fields require a collection selector.", step)
            fields = step.parameters.fields or next((out.fields for out in workflow.outputs if out.id == key), None) or {}
            if step.parameters.identity_field and step.parameters.identity_field not in fields:
                add("unresolved_field", "error", "The stable identity field is absent from extraction fields.", step)
            for name, spec in step.parameters.field_specs.items():
                if spec.type == "currency" and not spec.currency:
                    add("missing_unit", "error", "Choose an explicit currency code for " + name + ".", step)
            if step.parameters.allow_empty and (not step.parameters.collection_container or not step.parameters.empty_state_selector):
                add("missing_precondition", "error", "Empty collections need a visible container and empty-state indicator.", step)
            if step.parameters.collection_evidence != "observed":
                add("unsupported_extraction_selector", "warning", "Extraction selectors are proposed; live validation is unavailable until an authorized run.", step)
        selectors = ([s.value for s in step.target.selectors] if step.target else []) + [step.parameters.collection_selector or "", *(step.parameters.fields or {}).values()]
        if any("{{" in selector or "}}" in selector for selector in selectors):
            add("unresolved_variable", "error", "Selectors must be fixed observed locators. Use input variables in action values and expected results.", step)
    for output in workflow.outputs:
        if output.id not in producers:
            add("missing_required_output", "error", "No extraction produces the declared output: " + output.name)
        elif output.source_step_id and producers[output.id] != output.source_step_id:
            add("invalid_dependency", "error", "Output source does not match its extraction step: " + output.name)
    errors = [d.message for d in diagnostics if d.severity == "error"]
    warnings = [d.message for d in diagnostics if d.severity == "warning"]
    return workflow, WorkflowValidationResult(valid=not errors, errors=errors, warnings=warnings,
        diagnostics=diagnostics, workflow_id=workflow.id, step_count=len(steps), input_count=len(workflow.inputs))
