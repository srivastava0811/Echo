"use client";

import { Plus, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type {
  MonitoringCondition,
  MonitoringConditionType,
} from "@/types/phase4";
import type { WorkflowOutputDefinition } from "@/types/workflow";

const CONDITION_OPTIONS: Array<{
  value: MonitoringConditionType;
  label: string;
  needsField?: boolean;
  needsThreshold?: boolean;
}> = [
  { value: "any_meaningful_change", label: "Any meaningful change is detected" },
  { value: "new_record_discovered", label: "A new item or announcement is discovered" },
  { value: "record_removed", label: "A tracked item is removed" },
  { value: "selected_field_changed", label: "Selected field changes", needsField: true },
  {
    value: "numeric_below_threshold",
    label: "Numeric field drops below threshold",
    needsField: true,
    needsThreshold: true,
  },
  {
    value: "numeric_above_threshold",
    label: "Numeric field rises above threshold",
    needsField: true,
    needsThreshold: true,
  },
  {
    value: "numeric_changed_by",
    label: "Numeric field changes by at least",
    needsField: true,
    needsThreshold: true,
  },
  { value: "execution_failed", label: "Scheduled execution fails" },
  { value: "human_approval_required", label: "Human recovery approval is needed" },
  { value: "every_completed_execution", label: "Every completed execution" },
];

export function ConditionBuilder({
  conditions,
  outputs,
  onChange,
}: {
  conditions: MonitoringCondition[];
  outputs: WorkflowOutputDefinition[];
  onChange: (next: MonitoringCondition[]) => void;
}) {
  const availableFields: Array<{ outputId: string; field: string; label: string }> = [];
  for (const out of outputs) {
    if (out.fields) {
      for (const fieldName of Object.keys(out.fields)) {
        availableFields.push({
          outputId: out.id,
          field: fieldName,
          label: `${out.name} · ${fieldName}`,
        });
      }
    }
  }

  function addRule() {
    const newRule: MonitoringCondition = {
      id: `cond_${Date.now().toString(36)}`,
      condition_type: "new_record_discovered",
      output_id: outputs[0]?.id ?? null,
      field_name: availableFields[0]?.field ?? null,
      threshold_value: null,
      currency_or_unit: null,
      transition_only: true,
      repeat_notify: false,
      description: null,
    };
    onChange([...conditions, newRule]);
  }

  function updateRule(idx: number, patch: Partial<MonitoringCondition>) {
    onChange(conditions.map((c, i) => (i === idx ? { ...c, ...patch } : c)));
  }

  function removeRule(idx: number) {
    onChange(conditions.filter((_, i) => i !== idx));
  }

  return (
    <div className="space-y-3" data-testid="condition-builder">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-[13px] font-semibold text-ink-primary">
            Notify me when ({conditions.length})
          </p>
          <p className="text-[12px] text-ink-secondary">
            Deterministic rules evaluated after each run. Routine unchanged runs stay quiet by default.
          </p>
        </div>
        <Button type="button" variant="outline" size="sm" onClick={addRule} data-testid="add-condition-btn">
          <Plus className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Add Rule</span>
        </Button>
      </div>

      {conditions.length === 0 ? (
        <p className="rounded-button border border-dashed border-border bg-app px-4 py-3 text-[12.5px] text-ink-muted">
          No custom rules configured. Echo will still notify you automatically on new discoveries or execution failures.
        </p>
      ) : (
        <div className="space-y-2.5">
          {conditions.map((rule, idx) => {
            const meta = CONDITION_OPTIONS.find((o) => o.value === rule.condition_type);
            const isNumeric = Boolean(meta?.needsThreshold);
            return (
              <div
                key={rule.id}
                className="space-y-2.5 rounded-button border border-border bg-app p-3.5"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <select
                    aria-label="Condition rule type"
                    value={rule.condition_type}
                    onChange={(e) => {
                      const nextType = e.target.value as MonitoringConditionType;
                      const nextMeta = CONDITION_OPTIONS.find((o) => o.value === nextType);
                      updateRule(idx, {
                        condition_type: nextType,
                        field_name: nextMeta?.needsField
                          ? rule.field_name || availableFields[0]?.field || "price"
                          : null,
                        threshold_value: nextMeta?.needsThreshold
                          ? rule.threshold_value ?? 800
                          : null,
                      });
                    }}
                    className="h-9 flex-1 rounded-button border border-border bg-surface px-2.5 text-[13px] text-ink-primary"
                  >
                    {CONDITION_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>

                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    aria-label="Remove rule"
                    onClick={() => removeRule(idx)}
                  >
                    <Trash2 className="h-3.5 w-3.5 text-status-error" aria-hidden="true" />
                  </Button>
                </div>

                {meta?.needsField ? (
                  <div className="grid gap-2 sm:grid-cols-3">
                    {availableFields.length > 0 ? (
                      <select
                        aria-label="Target output field"
                        value={rule.field_name || ""}
                        onChange={(e) => updateRule(idx, { field_name: e.target.value })}
                        className="h-9 rounded-button border border-border bg-surface px-2.5 text-[12.5px] text-ink-primary"
                      >
                        {availableFields.map((f) => (
                          <option key={`${f.outputId}-${f.field}`} value={f.field}>
                            {f.label}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <Input
                        value={rule.field_name || ""}
                        onChange={(e) => updateRule(idx, { field_name: e.target.value })}
                        placeholder="Field name (e.g. price)"
                      />
                    )}

                    {isNumeric ? (
                      <>
                        <Input
                          type="number"
                          value={rule.threshold_value ?? ""}
                          onChange={(e) =>
                            updateRule(idx, {
                              threshold_value: e.target.value === "" ? null : Number(e.target.value),
                            })
                          }
                          placeholder="Threshold (e.g. 800)"
                        />
                        <Input
                          value={rule.currency_or_unit || ""}
                          onChange={(e) =>
                            updateRule(idx, { currency_or_unit: e.target.value || null })
                          }
                          placeholder="Unit / Currency (optional, USD)"
                        />
                      </>
                    ) : null}
                  </div>
                ) : null}

                {isNumeric ? (
                  <label className="flex cursor-pointer items-center gap-2 text-[12px] text-ink-secondary">
                    <input
                      type="checkbox"
                      checked={rule.transition_only}
                      onChange={(e) =>
                        updateRule(idx, {
                          transition_only: e.target.checked,
                          repeat_notify: !e.target.checked,
                        })
                      }
                    />
                    <span>Notify once when threshold is first crossed (avoid duplicate alerts)</span>
                  </label>
                ) : null}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
