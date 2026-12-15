"use client";

import { useState } from "react";
import { ArrowUp, ArrowDown, Trash2, Pencil, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { workflowsService } from "@/services/workflows-service";
import type { WorkflowRecord, WorkflowStep, WorkflowDefinition, WorkflowValidationResult, ExtractionField } from "@/types/workflow";
import type { ExtractedOutput } from "@/types/execution";

export function chainSteps(steps: WorkflowStep[]) {
  return steps.map((step, i) => ({ ...step, next_step: steps[i + 1]?.id ?? null }));
}

export function CompilerFeedback({ result }: { result: WorkflowValidationResult }) {
  return <section aria-label="Workflow validation" className="rounded-panel border border-border bg-surface p-4 text-[13px]">
    <p className="font-semibold text-ink-primary">{result.valid ? "Ready for review" : "Corrections required before approval"}</p>
    {result.errors.map((message, i) => <p role="alert" key={`e${i}`} className="mt-2 text-status-error">{message}</p>)}
    {!!result.warnings.length && <details className="mt-2 text-ink-secondary"><summary className="cursor-pointer">Review notes ({result.warnings.length})</summary>
      {result.warnings.map((message, i) => <p key={i} className="mt-2">{message}</p>)}</details>}
    {!!result.diagnostics?.some(d => d.severity === "info") && <details className="mt-2"><summary>Compiler corrections</summary>{result.diagnostics.filter(d => d.severity === "info").map((d, i) => <p key={i}>{d.message}</p>)}</details>}
  </section>;
}

export function ExtractionPreview({ step, sample }: { step: WorkflowStep; sample?: ExtractedOutput }) {
  const values = sample?.valid && Array.isArray(sample.value) ? sample.value.slice(0, 2) as Record<string, unknown>[] : [];
  return <section aria-label={`Expected output: ${step.name}`} className="mt-3 text-[13px] text-ink-secondary">
    <p className="font-medium text-ink-primary">Expected output · {step.parameters.output_key}</p>
    <p>{sample?.valid ? "Sample values from the authorized execution in this session." : "Structure preview. Values and selector validity are verified during an authorized run."}</p>
    <div className="mt-2 overflow-x-auto"><table className="w-full text-left"><thead><tr><th>Field</th><th>Type</th><th>Required</th><th>Evidence</th>{values.length > 0 && <th>Actual sample</th>}</tr></thead>
      <tbody>{Object.keys(step.parameters.fields ?? {}).map(key => {
        const spec = step.parameters.field_specs?.[key];
        return <tr key={key} className="border-t border-border"><td className="py-2">{spec?.label || key}</td><td>{spec?.type ?? "text"}{spec?.currency ? ` · ${spec.currency}` : ""}</td><td>{spec?.required === false ? "Optional" : "Required"}</td><td>{spec?.evidence === "observed" ? "Recorded" : "Proposed · unverified"}</td>{values.length > 0 && <td className="max-w-xs break-words">{values.map(value => String(value[key] ?? "—")).join("; ")}</td>}</tr>;
      })}</tbody></table></div>
    {step.parameters.allow_empty && <p>Empty collections require a visible container and a configured empty-state indicator.</p>}
  </section>;
}

export function WorkflowEditor({ workflow, onSaved, onEditingChange }: { workflow: WorkflowRecord; onSaved: (record: WorkflowRecord) => void; onEditingChange?: (editing: boolean) => void }) {
  const [draft, setDraft] = useState<WorkflowDefinition | null>(null);
  const [result, setResult] = useState<WorkflowValidationResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  if (!draft) return <Button variant="outline" onClick={() => { setDraft(structuredClone(workflow.definition)); setResult(null); setError(""); onEditingChange?.(true); }}><Pencil className="h-4 w-4" />Edit automation</Button>;
  const updateStep = (id: string, update: (step: WorkflowStep) => WorkflowStep) => {
    setDraft({ ...draft, steps: draft.steps.map(s => s.id === id ? update(s) : s) }); setResult(null);
  };
  const move = (index: number, delta: number) => {
    const steps = [...draft.steps];
    [steps[index], steps[index + delta]] = [steps[index + delta], steps[index]];
    setDraft({ ...draft, steps: chainSteps(steps), entry_step: steps[0].id }); setResult(null);
  };
  const normalized = () => ({ ...draft, steps: chainSteps(draft.steps), entry_step: draft.steps[0].id });
  async function submit(save: boolean) {
    setBusy(true); setError("");
    try {
      const definition = normalized();
      const checked = await workflowsService.validate(definition); setResult(checked);
      if (save) {
        const saved = await workflowsService.update(workflow.id, { name: definition.name, description: definition.description, steps: definition.steps, outputs: definition.outputs });
        onSaved(saved); setDraft(null); onEditingChange?.(false);
      }
    } catch (err) { setError(err instanceof Error ? err.message : "Could not save changes."); }
    finally { setBusy(false); }
  }
  return <section aria-label="Edit automation" className="space-y-4 rounded-panel border border-border bg-surface p-5">
    <div><h2 className="font-semibold text-ink-primary">Correct your automation</h2><p className="text-[13px] text-ink-secondary">Saving browser or extraction changes requires reapproval and pauses dependent monitors.</p></div>
    <label className="block text-[13px]">Name<Input value={draft.name} onChange={e => setDraft({ ...draft, name: e.target.value })} /></label>
    <label className="block text-[13px]">Description<Input value={draft.description} onChange={e => setDraft({ ...draft, description: e.target.value })} /></label>
    {draft.steps.map((step, index) => <article key={step.id} className="space-y-3 rounded-panel border border-border bg-app p-4">
      <div className="flex flex-wrap items-center gap-2"><span className="mr-auto text-[14px] font-medium">{index + 1}. {step.name}</span>
        <Button size="sm" variant="ghost" aria-label={`Move ${step.name} up`} disabled={index === 0} onClick={() => move(index, -1)}><ArrowUp className="h-4 w-4" /></Button>
        <Button size="sm" variant="ghost" aria-label={`Move ${step.name} down`} disabled={index === draft.steps.length - 1} onClick={() => move(index, 1)}><ArrowDown className="h-4 w-4" /></Button>
        <Button size="sm" variant="ghost" aria-label={`Remove ${step.name}`} disabled={draft.steps.length === 1} onClick={() => {
          const steps = chainSteps(draft.steps.filter(s => s.id !== step.id));
          setDraft({ ...draft, steps, entry_step: steps[0].id, outputs: draft.outputs.filter(o => o.source_step_id !== step.id && o.id !== step.parameters.output_key) }); setResult(null);
        }}><Trash2 className="h-4 w-4" /></Button></div>
      <p className="text-[13px] text-ink-secondary">{step.intent}</p>
      {(["url", "value", "option_value", "option_label", "wait_ms"] as const).filter(key => step.parameters[key] != null).map(key => <label key={key} className="block text-[13px]">{key === "url" ? "Destination" : key.replaceAll("_", " ")}<Input aria-label={`${step.name} ${key}`} value={String(step.parameters[key] ?? "")} onChange={e => updateStep(step.id, s => ({ ...s, parameters: { ...s.parameters, [key]: key === "wait_ms" ? Number(e.target.value) : e.target.value } }))} /></label>)}
      {step.type === "extract" && <ExtractionPreview step={step} />}
      <details className="text-[13px]"><summary className="cursor-pointer text-ink-secondary">Target and validation details</summary><div className="mt-3 space-y-3">
        {step.target?.selectors.map((selector, i) => <label key={i} className="block">{i === 0 ? "Current selector" : "Alternative selector"} · {selector.type}<Input value={selector.value} onChange={e => updateStep(step.id, s => ({ ...s, target: { ...s.target!, selectors: s.target!.selectors.map((sel, j) => j === i ? { ...sel, value: e.target.value } : sel) } }))} /></label>)}
        {step.type === "extract" && <>
          <label className="block">Collection selector<Input value={step.parameters.collection_selector ?? ""} onChange={e => updateStep(step.id, s => ({ ...s, parameters: { ...s.parameters, collection_selector: e.target.value } }))} /></label>
          <label className="block">Collection container<Input value={step.parameters.collection_container ?? ""} onChange={e => updateStep(step.id, s => ({ ...s, parameters: { ...s.parameters, collection_container: e.target.value || null } }))} /></label>
          <label className="block">Stable identity field<Input value={step.parameters.identity_field ?? ""} onChange={e => updateStep(step.id, s => ({ ...s, parameters: { ...s.parameters, identity_field: e.target.value || null } }))} /></label>
          <label className="block"><input type="checkbox" checked={step.parameters.allow_empty ?? false} onChange={e => updateStep(step.id, s => ({ ...s, parameters: { ...s.parameters, allow_empty: e.target.checked } }))} /> Allow a verified empty collection</label>
          {step.parameters.allow_empty && <label className="block">Empty-state indicator selector<Input value={step.parameters.empty_state_selector ?? ""} onChange={e => updateStep(step.id, s => ({ ...s, parameters: { ...s.parameters, empty_state_selector: e.target.value || null } }))} /></label>}
          {Object.entries(step.parameters.fields ?? {}).map(([key, selector]) => {
            const spec = step.parameters.field_specs?.[key] ?? { type: "text", required: true, evidence: "proposed" };
            return <fieldset key={key} className="space-y-2 border border-border p-3"><legend>{key}</legend>
              <label className="block">Field name<Input defaultValue={key} onBlur={e => { const name = e.target.value.trim(); if (name && name !== key && !step.parameters.fields?.[name]) updateStep(step.id, s => { const fields = { ...s.parameters.fields }; delete fields[key]; const specs = { ...s.parameters.field_specs }; delete specs[key]; return { ...s, parameters: { ...s.parameters, fields: { ...fields, [name]: selector }, field_specs: { ...specs, [name]: spec }, identity_field: s.parameters.identity_field === key ? name : s.parameters.identity_field } }; }); }} /></label>
              <label className="block">Relative selector<Input aria-label={`${key} selector`} value={selector} onChange={e => updateStep(step.id, s => ({ ...s, parameters: { ...s.parameters, fields: { ...s.parameters.fields, [key]: e.target.value }, field_specs: { ...s.parameters.field_specs, [key]: { ...spec, evidence: "proposed" } } } }))} /></label>
              <label>Type <select className="rounded-button border border-border bg-surface p-2" aria-label={`${key} type`} value={spec.type} onChange={e => updateStep(step.id, s => ({ ...s, parameters: { ...s.parameters, field_specs: { ...s.parameters.field_specs, [key]: { ...spec, type: e.target.value as ExtractionField["type"] } } } }))}>{["text", "integer", "number", "currency", "boolean", "url", "date"].map(t => <option key={t}>{t}</option>)}</select></label>
              <label className="ml-3"><input type="checkbox" checked={spec.required} onChange={e => updateStep(step.id, s => ({ ...s, parameters: { ...s.parameters, field_specs: { ...s.parameters.field_specs, [key]: { ...spec, required: e.target.checked } } } }))} /> Required</label>
              {spec.type === "currency" && <label className="block">Currency code<Input value={spec.currency ?? ""} placeholder="USD" onChange={e => updateStep(step.id, s => ({ ...s, parameters: { ...s.parameters, field_specs: { ...s.parameters.field_specs, [key]: { ...spec, currency: e.target.value } } } }))} /></label>}
              <Button size="sm" variant="ghost" onClick={() => updateStep(step.id, s => { const fields = { ...s.parameters.fields }; const specs = { ...s.parameters.field_specs }; delete fields[key]; delete specs[key]; return { ...s, parameters: { ...s.parameters, fields, field_specs: specs } }; })}>Remove field</Button>
            </fieldset>;
          })}
          <Button size="sm" variant="outline" onClick={() => updateStep(step.id, s => { let key = "field"; while (key in (s.parameters.fields ?? {})) key += "_new"; return { ...s, parameters: { ...s.parameters, fields: { ...s.parameters.fields, [key]: ":scope" } } }; })}><Plus className="h-3 w-3" />Add field</Button>
        </>}
        <label className="block">Required earlier steps (IDs, comma separated)<Input value={(step.depends_on ?? []).join(", ")} onChange={e => updateStep(step.id, s => ({ ...s, depends_on: e.target.value.split(",").map(v => v.trim()).filter(Boolean) }))} /></label>
        {step.expected_outcomes.map((condition, i) => <div key={i} className="space-y-2"><label className="block">Expected result · {condition.type}<Input value={condition.expected} onChange={e => updateStep(step.id, s => ({ ...s, expected_outcomes: s.expected_outcomes.map((c, j) => i === j ? { ...c, expected: e.target.value } : c) }))} /></label>
          {condition.type.startsWith("element_") && <label className="block">Result selector (CSS)<Input value={condition.target_selector?.value ?? ""} onChange={e => updateStep(step.id, s => ({ ...s, expected_outcomes: s.expected_outcomes.map((c, j) => i === j ? { ...c, target_selector: { type: "css", value: e.target.value, confidence: 1 } } : c) }))} /></label>}</div>)}
      </div></details>
    </article>)}
    {error && <p role="alert" className="text-status-error">{error}</p>}
    {result && <CompilerFeedback result={result} />}
    <div className="flex flex-wrap gap-2"><Button disabled={busy} variant="outline" onClick={() => void submit(false)}>Validate changes</Button><Button disabled={busy || !draft.name.trim()} onClick={() => void submit(true)}>Save for review</Button><Button variant="ghost" disabled={busy} onClick={() => { setDraft(null); onEditingChange?.(false); }}>Cancel</Button></div>
  </section>;
}
