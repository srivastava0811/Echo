"""Restore executable recording evidence without asking a model to sort or deduplicate it."""

from app.agents.workflow_builder.schemas import WorkflowBuilderDraft
from app.schemas.action import ActionParameters, ValidationCondition
from app.schemas.recording import BrowserEvent, RecordingSession
from app.schemas.workflow import WorkflowStep, WorkflowTarget


def _action_type(event: BrowserEvent) -> str:
    if event.type.value == "input":
        return "fill"
    if event.type.value == "checkbox":
        if event.parameters.checked is None:
            raise ValueError(f"Checkbox event '{event.id}' has no recorded checked state.")
        return "check" if event.parameters.checked else "uncheck"
    return event.type.value


def restore_demonstrated_sequence(draft: WorkflowBuilderDraft, session: RecordingSession):
    """Use recorded identities/order; preserve additions at their demonstrated anchors.

    Input events were already consolidated by the recording pipeline. Repeated
    nonadjacent interactions are separate state transitions, never duplicates.
    Intermediate navigation observations are retained only when the draft uses
    them: they can be URL changes caused by an action, rather than new user actions.
    Unknown evidence and conflicting dependencies remain compiler errors.
    """
    draft = draft.model_copy(deep=True)
    positions = {event.id: i for i, event in enumerate(session.events)}
    referenced = {eid for step in draft.steps for eid in step.source_event_ids}
    if referenced - positions.keys():
        raise ValueError("The draft references events absent from the recording; correct its provenance.")
    by_id = {event.id: event for event in session.events}
    submission_triggers = {}
    for event in session.events:
        trigger = by_id.get(event.parameters.trigger_event_id)
        if event.type.value == "submit" and trigger and trigger.type.value == "click":
            between = session.events[positions[trigger.id] + 1:positions[event.id]]
            elapsed = (event.timestamp - trigger.timestamp).total_seconds()
            if (0 <= elapsed < 1 and positions[trigger.id] < positions[event.id]
                    and not any(e.type.value not in {"input", "navigate"} for e in between)):
                submission_triggers[trigger.id] = event.id
    events = [event for i, event in enumerate(session.events)
              if event.id not in submission_triggers and (event.type.value not in {"navigate", "scroll"}
              or i == 0 or event.id in referenced)]
    steps = []
    used = set()
    notes = []
    ids = {step.id for step in draft.steps}

    def unique_id(index):
        name = f"recorded_{index}"
        while name in ids:
            name += "_r"
        ids.add(name)
        return name

    for event in events:
        action = _action_type(event)
        candidates = [step for step in draft.steps if step.type.value == action
                      and event.id in step.source_event_ids and step.id not in used]
        if len(candidates) > 1:
            raise ValueError(f"Multiple actions claim recorded event '{event.id}'; correct the draft mapping.")
        original = candidates[0] if candidates else None
        if original:
            used.add(original.id)
            step = original.model_copy(deep=True)
        else:
            label = (event.element.accessible_name or event.element.visible_text or event.element.tag_name) if event.element else action
            step = WorkflowStep(id=unique_id(event.sequence_number), type=action,
                                name=f"{action.title()} {label}"[:160],
                                intent="Replay the explicitly demonstrated action.")
            notes.append(f"Restored omitted {action} event {event.id}.")
        step.source_event_ids = [event.id]
        if event.element:
            # Selectors belong to this exact occurrence, not another similar click.
            if not event.selectors:
                raise ValueError(f"Recorded event '{event.id}' has no executable selector; review its target.")
            step.target = WorkflowTarget(role=event.element.role,
                accessible_name=event.element.accessible_name, tag_name=event.element.tag_name,
                associated_label=event.element.associated_label, placeholder=event.element.placeholder,
                test_id=event.element.test_id, selectors=event.selectors,
                semantic_context=event.element.surrounding_context)
        params = event.parameters
        if action == "navigate":
            step.parameters = ActionParameters(url=params.url or event.page_url)
        elif action in {"fill", "select"}:
            variables = [var for var in draft.inputs if event.id in var.source_event_ids]
            if len(variables) > 1:
                raise ValueError(f"Multiple inputs claim recorded event '{event.id}'.")
            templated = f"{{{{inputs.{variables[0].id}}}}}" if variables else None
            if action == "fill":
                step.parameters = ActionParameters(value=templated or params.value)
            else:
                step.parameters = ActionParameters(option_value=templated or params.selected_value,
                    option_label=params.selected_label if not (templated or params.selected_value) else None)
        elif action == "click":
            step.parameters = ActionParameters(button=params.button)
        elif action in {"submit", "check", "uncheck", "radio"}:
            step.parameters = ActionParameters()
            if action == "submit":
                step.requires_approval = True
        elif action == "scroll":
            step.parameters = ActionParameters(scroll_x=params.scroll_x, scroll_y=params.scroll_y)
        steps.append(step)

    # Ground a proposed visibility assertion in the next recorded control when
    # the model supplied no selector. This verifies continuation, not prose intent.
    for i, step in enumerate(steps[:-1]):
        following = steps[i + 1]
        for condition in step.expected_outcomes:
            if (condition.type.value == "element_visible" and condition.target_selector is None
                    and following.target and following.target.selectors):
                condition.target_selector = following.target.selectors[0]
                condition.expected = following.target.accessible_name or following.name
                notes.append(f"Grounded {step.id} visibility in the next demonstrated control.")

    # Additions stay attached to their previous demonstrated source, even when
    # the model moved that source out of order. Explicit dependencies still gate approval.
    additions = {}
    replaced = {}
    anchor = -1
    for step in draft.steps:
        if step.type.value == "click" and any(eid in submission_triggers for eid in step.source_event_ids):
            used.add(step.id)
            notes.append(f"Represented {step.id} and its observed submit as one submission gesture.")
        refs = [positions[eid] for eid in step.source_event_ids if eid in positions]
        if step.id not in used and step.type.value in {"click", "fill", "select", "check", "uncheck", "radio", "submit"} and refs:
            replacement = next((recorded for recorded in steps if any(e in recorded.source_event_ids for e in step.source_event_ids)), None)
            if replacement:
                used.add(step.id)
                replaced[step.id] = replacement.id
                notes.append(f"Replaced {step.id} with the action type demonstrated by its source event.")
        if step.id in used:
            anchor = min(refs) if refs else anchor
            continue
        at = max(refs) if refs else anchor
        additions.setdefault(at, []).append(step)
    ordered = []
    for at, step in sorted([(positions[s.source_event_ids[0]], s) for s in steps], key=lambda pair: pair[0]):
        for key in sorted(k for k in additions if k < at):
            ordered.extend(additions.pop(key))
        ordered.append(step)
        ordered.extend(additions.pop(at, []))
    for key in sorted(additions):
        ordered.extend(additions[key])
    if not ordered or ordered[0].type.value != "navigate":
        ordered.insert(0, WorkflowStep(id=unique_id(0), type="navigate", name="Open recorded page",
            intent="Start at the authorized recording URL.", parameters=ActionParameters(url=session.start_url)))
        notes.append("Restored navigation to the recorded start page.")

    # A standalone content-change check has no earlier-action baseline. Attach
    # it to the actual interaction, or replace it with an exact field readback.
    event_steps = {eid: step.id for step in steps for eid in step.source_event_ids}
    remapped = {step.id: event_steps[submission_triggers[eid]] for step in draft.steps
                if step.type.value == "click" for eid in step.source_event_ids if eid in submission_triggers}
    remapped.update(replaced)
    result = []
    for step in ordered:
        only_change_check = (step.type.value == "validate" and not step.preconditions
            and not step.depends_on and not step.requires_approval
            and (step.parameters.condition is None or step.parameters.condition.value == "results_updated")
            and all(c.type.value == "results_updated" for c in step.expected_outcomes)
            and (step.expected_outcomes or step.parameters.condition))
        previous = result[-1] if result else None
        if only_change_check and previous and previous.type.value in {"click", "submit", "select", "fill"}:
            conditions = step.expected_outcomes or [ValidationCondition(type="results_updated", expected=step.parameters.expected or "true")]
            previous.expected_outcomes.extend(conditions)
            previous.objective_critical |= step.objective_critical
            remapped[step.id] = previous.id
            notes.append(f"Attached {step.id} result check to its preceding action {previous.id}.")
            continue
        result.append(step)
    for step in result:
        step.depends_on = list(dict.fromkeys(remapped.get(dep, dep) for dep in step.depends_on))
        if step.type.value in {"fill", "select"} and step.target:
            value = step.parameters.value if step.type.value == "fill" else step.parameters.option_value
            if value is not None:
                had_change = any(c.type.value == "results_updated" for c in step.expected_outcomes)
                step.expected_outcomes = [c for c in step.expected_outcomes if c.type.value != "results_updated"]
                if not any(c.type.value == "element_value_equals" for c in step.expected_outcomes):
                    step.expected_outcomes.append(ValidationCondition(type="element_value_equals", expected=value,
                        target_selector=step.target.selectors[0]))
                for condition in step.expected_outcomes:
                    if condition.type.value == "element_value_equals":
                        condition.expected = value
                        condition.target_selector = step.target.selectors[0]
                if had_change:
                    notes.append(f"Replaced {step.id} generic content change with exact control-value verification.")
    if [s.id for s in result] != [s.id for s in draft.steps]:
        notes.append("Restored demonstrated chronology and kept proposed checks at their action anchors.")
    return result, notes
