"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Copy,
  Loader2,
  Play,
  Shield,
  Square,
  Trash2,
  XCircle,
} from "lucide-react";
import { AgentExecutionCanvas } from "@/components/canvas/agent-execution-canvas";
import { JsonPreview } from "@/components/recordings/json-preview";
import { ErrorState } from "@/components/shared/error-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast";
import { executionsService } from "@/services/executions-service";
import { runEventsClient } from "@/services/run-events-client";
import { workflowsService } from "@/services/workflows-service";
import {
  EXECUTION_PIPELINE_NODES,
  type ExecutionEvent,
} from "@/types/events";
import type { ExecutionMode, ExecutionRecord } from "@/types/execution";
import type { WorkflowInputVariable, WorkflowRecord } from "@/types/workflow";
import { formatDurationMs, formatTimestamp } from "@/utils/format";

export function WorkflowDetailView({ workflowId }: { workflowId: string }) {
  const router = useRouter();
  const { notify } = useToast();
  const [workflow, setWorkflow] = useState<WorkflowRecord | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [metaOpen, setMetaOpen] = useState(false);
  const [varConfigOpen, setVarConfigOpen] = useState(false);
  const [stepsOpen, setStepsOpen] = useState(false);

  // Run state
  const [runInputs, setRunInputs] = useState<Record<string, string | number | boolean>>({});
  const [executionMode, setExecutionMode] = useState<ExecutionMode>("headed");
  const [userConfirmed, setUserConfirmed] = useState(false);
  const [executing, setExecuting] = useState(false);
  const [activeExec, setActiveExec] = useState<ExecutionRecord | null>(null);
  const [execEvents, setExecEvents] = useState<ExecutionEvent[]>([]);
  const unsubRef = useRef<(() => void) | null>(null);

  const loadWorkflow = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const rec = await workflowsService.getById(workflowId);
      setWorkflow(rec);
      const initialInputs: Record<string, string | number | boolean> = {};
      for (const v of rec.definition.inputs) {
        if (v.default !== undefined && v.default !== null) {
          initialInputs[v.id] = v.default;
        } else if (v.type === "boolean") {
          initialInputs[v.id] = false;
        } else {
          initialInputs[v.id] = "";
        }
      }
      setRunInputs(initialInputs);
      setExecutionMode(rec.definition.settings.execution_mode);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load workflow.");
    } finally {
      setLoading(false);
    }
  }, [workflowId]);

  useEffect(() => {
    void loadWorkflow();
    return () => {
      unsubRef.current?.();
    };
  }, [loadWorkflow]);

  async function handleApprove() {
    if (!workflow) return;
    setSaving(true);
    try {
      const updated = await workflowsService.approve(workflow.id);
      setWorkflow(updated);
      notify({ title: "Workflow approved for execution", tone: "success" });
    } catch (err) {
      notify({
        title: err instanceof Error ? err.message : "Approval failed",
        tone: "error",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleReject() {
    if (!workflow) return;
    setSaving(true);
    try {
      const updated = await workflowsService.reject(workflow.id);
      setWorkflow(updated);
      notify({ title: "Workflow rejected", tone: "info" });
    } catch (err) {
      notify({
        title: err instanceof Error ? err.message : "Rejection failed",
        tone: "error",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleDuplicate() {
    if (!workflow) return;
    try {
      const cloned = await workflowsService.duplicate(workflow.id);
      notify({ title: "Duplicated workflow into new draft", tone: "success" });
      router.push(`/workflows/${encodeURIComponent(cloned.id)}`);
    } catch (err) {
      notify({
        title: err instanceof Error ? err.message : "Duplicate failed",
        tone: "error",
      });
    }
  }

  async function handleDelete() {
    if (!workflow) return;
    try {
      await workflowsService.deleteById(workflow.id);
      notify({ title: "Workflow deleted", tone: "success" });
      router.push("/workflows");
    } catch (err) {
      notify({
        title: err instanceof Error ? err.message : "Delete failed",
        tone: "error",
      });
    }
  }

  async function handleUpdateVariable(updatedVar: WorkflowInputVariable) {
    if (!workflow) return;
    setSaving(true);
    try {
      const nextInputs = workflow.definition.inputs.map((item) =>
        item.id === updatedVar.id ? updatedVar : item
      );
      const saved = await workflowsService.update(workflow.id, { inputs: nextInputs });
      setWorkflow(saved);
      notify({
        title:
          saved.status === "draft" && workflow.status === "approved"
            ? "Variable saved (re-approval required)"
            : "Variable updated",
        tone: "success",
      });
    } catch (err) {
      notify({
        title: err instanceof Error ? err.message : "Failed to save variable",
        tone: "error",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleConvertVariableToConstant(varId: string) {
    if (!workflow) return;
    const variable = workflow.definition.inputs.find((v) => v.id === varId);
    if (!variable) return;
    const replacementValue = String(
      variable.default ?? variable.original_value ?? ""
    );
    const updatedSteps = workflow.definition.steps.map((step) => {
      const params = { ...step.parameters };
      const refToken = `{{inputs.${varId}}}`;
      if (params.value === refToken) params.value = replacementValue;
      if (params.option_value === refToken) params.option_value = replacementValue;
      if (params.option_label === refToken) params.option_label = replacementValue;
      return { ...step, parameters: params };
    });
    const remainingInputs = workflow.definition.inputs.filter((v) => v.id !== varId);

    setSaving(true);
    try {
      const saved = await workflowsService.update(workflow.id, {
        inputs: remainingInputs,
        steps: updatedSteps,
      });
      setWorkflow(saved);
      notify({ title: `Converted '${variable.name}' into constant`, tone: "success" });
    } catch (err) {
      notify({
        title: err instanceof Error ? err.message : "Failed to convert variable",
        tone: "error",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handlePromoteStepToVariable(stepId: string) {
    if (!workflow) return;
    setSaving(true);
    try {
      const saved = await workflowsService.update(workflow.id, {
        promote_constant_step_id: stepId,
      });
      setWorkflow(saved);
      notify({ title: "Promoted constant to workflow variable", tone: "success" });
    } catch (err) {
      notify({
        title: err instanceof Error ? err.message : "Failed to promote constant",
        tone: "error",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleExecute() {
    if (!workflow || executing) return;
    setExecuting(true);
    setExecEvents([]);
    setActiveExec(null);

    try {
      const payloadInputs: Record<string, string | number | boolean> = {};
      for (const v of workflow.definition.inputs) {
        const raw = runInputs[v.id];
        if (raw === undefined || raw === "") {
          if (v.default !== undefined && v.default !== null) {
            payloadInputs[v.id] = v.default;
          }
        } else if (v.type === "integer") {
          payloadInputs[v.id] = Number.parseInt(String(raw), 10);
        } else if (v.type === "number") {
          payloadInputs[v.id] = Number.parseFloat(String(raw));
        } else if (v.type === "boolean") {
          payloadInputs[v.id] = Boolean(raw);
        } else {
          payloadInputs[v.id] = String(raw);
        }
      }

      const queued = await workflowsService.execute(workflow.id, {
        inputs: payloadInputs,
        execution_mode: executionMode,
        user_confirmed: userConfirmed,
      });
      setActiveExec(queued);

      unsubRef.current?.();
      unsubRef.current = runEventsClient.subscribe(
        queued.run_id,
        (evt) => {
          setExecEvents((prev) =>
            prev.some((e) => e.id === evt.id) ? prev : [...prev, evt]
          );
        },
        () => {
          void executionsService
            .getById(queued.execution_id)
            .then((finalRec) => {
              setActiveExec(finalRec);
              setExecuting(false);
              notify({
                title:
                  finalRec.status === "completed" || finalRec.status === "succeeded"
                    ? "Workflow execution completed"
                    : `Execution finished: ${finalRec.status}`,
                tone:
                  finalRec.status === "completed" || finalRec.status === "succeeded"
                    ? "success"
                    : "error",
              });
            })
            .catch(() => {
              setExecuting(false);
            });
        }
      );
    } catch (err) {
      setExecuting(false);
      notify({
        title: err instanceof Error ? err.message : "Failed to start execution",
        tone: "error",
      });
    }
  }

  async function handleCancelExecution() {
    if (!activeExec) return;
    try {
      const cancelled = await executionsService.cancel(activeExec.execution_id);
      setActiveExec(cancelled);
      setExecuting(false);
      notify({ title: "Execution cancelled", tone: "info" });
    } catch {
      setExecuting(false);
    }
  }

  if (loading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-24 w-full" />
        <Skeleton className="h-80 w-full" />
      </div>
    );
  }

  if (error || !workflow) {
    return (
      <ErrorState
        title="Unable to load workflow"
        message={error || "Workflow not found."}
        onRetry={() => void loadWorkflow()}
      />
    );
  }

  const isApproved = workflow.status === "approved";

  return (
    <div className="space-y-6">
      <div>
        <Link
          href="/workflows"
          className="inline-flex items-center gap-1.5 text-[13px] font-medium text-ink-secondary hover:text-ink-primary"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Back to Workflows</span>
        </Link>
      </div>

      <header className="space-y-3 border-b border-border pb-4">
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="text-[24px] font-semibold leading-8 tracking-[-0.02em] text-ink-primary">
                {workflow.name}
              </h1>
              <Badge variant={isApproved ? "success" : "warning"}>
                {workflow.status}
              </Badge>
              <span className="font-mono text-[12px] text-ink-muted">
                v{workflow.version}
              </span>
              <button
                type="button"
                onClick={() => setMetaOpen((prev) => !prev)}
                className="inline-flex items-center gap-1 rounded-button px-2 py-0.5 text-[12px] text-ink-muted transition-surface hover:bg-hover hover:text-ink-primary"
                data-testid="toggle-workflow-meta"
              >
                {metaOpen ? (
                  <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                ) : (
                  <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                <span>Details</span>
              </button>
            </div>
            {workflow.description ? (
              <p className="mt-1 max-w-2xl text-[13px] text-ink-secondary">
                {workflow.description}
              </p>
            ) : null}
          </div>

          <div className="flex shrink-0 flex-wrap items-center gap-2">
            {!isApproved ? (
              <Button
                size="sm"
                onClick={() => void handleApprove()}
                disabled={saving}
                data-testid="approve-workflow-btn"
              >
                <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Approve Workflow</span>
              </Button>
            ) : null}
            <Button
              variant="outline"
              size="sm"
              onClick={() => void handleReject()}
              disabled={saving}
            >
              <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Reject</span>
            </Button>
            <Button variant="outline" size="sm" onClick={() => void handleDuplicate()}>
              <Copy className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Duplicate</span>
            </Button>
            <Button variant="ghost" size="sm" onClick={() => void handleDelete()}>
              <Trash2 className="h-3.5 w-3.5 text-status-error" aria-hidden="true" />
              <span>Delete</span>
            </Button>
          </div>
        </div>

        {metaOpen ? (
          <div className="grid divide-y divide-border overflow-hidden rounded-panel border border-border bg-surface text-[12px] sm:grid-cols-2 sm:divide-x sm:divide-y-0 lg:grid-cols-4">
            <div className="px-4 py-2.5">
              <span className="block text-[11px] text-ink-muted">Workflow ID</span>
              <span className="font-mono text-ink-primary">{workflow.id}</span>
            </div>
            <div className="px-4 py-2.5">
              <span className="block text-[11px] text-ink-muted">Source Recording</span>
              {workflow.source_recording_id ? (
                <Link
                  href={`/recordings/${encodeURIComponent(workflow.source_recording_id)}`}
                  className="font-mono text-accent-text hover:underline"
                >
                  {workflow.source_recording_id}
                </Link>
              ) : (
                <span className="font-mono text-ink-muted">—</span>
              )}
            </div>
            <div className="px-4 py-2.5">
              <span className="block text-[11px] text-ink-muted">Approved Origins</span>
              <span className="block truncate font-mono text-ink-primary">
                {workflow.definition.permissions.allowed_origins.join(", ")}
              </span>
            </div>
            <div className="px-4 py-2.5">
              <span className="block text-[11px] text-ink-muted">Updated</span>
              <span className="font-mono tabular-nums text-ink-primary">
                {formatTimestamp(workflow.updated_at)}
              </span>
            </div>
          </div>
        ) : null}

        {workflow.proposed_actions_count > 0 ? (
          <div className="flex items-start gap-2.5 rounded-panel border border-[var(--status-warning-border)] bg-[var(--status-warning-bg)] px-4 py-2.5 text-[12px] text-status-warning">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <div>
              <strong>Review notice:</strong> {workflow.proposed_actions_count} agent-proposed
              addition(s) included in this workflow.
            </div>
          </div>
        ) : null}
      </header>

      <section
        aria-label="Run workflow"
        className="rounded-panel border border-[var(--accent-border)] bg-surface px-4 py-3.5"
      >
        {!isApproved ? (
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="text-[13px] text-ink-secondary">
              This workflow is currently <strong className="text-ink-primary">{workflow.status}</strong>. Approve it to unlock Playwright execution.
            </div>
            <Button
              size="sm"
              onClick={() => void handleApprove()}
              disabled={saving}
            >
              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Approve &amp; Unlock Execute</span>
            </Button>
          </div>
        ) : (
          <div className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
            <div className="flex flex-1 flex-wrap items-end gap-3">
              {workflow.definition.inputs.map((v) => (
                <label
                  key={v.id}
                  className="block min-w-[200px] flex-1 text-[12px] font-medium text-ink-primary sm:max-w-xs"
                >
                  {v.name} {v.required ? "*" : ""}
                  <span className="ml-1 font-mono text-[11px] font-normal text-ink-muted">
                    ({v.type})
                  </span>
                  <Input
                    className="mt-1 h-9 font-mono text-[13px]"
                    value={String(runInputs[v.id] ?? "")}
                    onChange={(e) =>
                      setRunInputs((prev) => ({ ...prev, [v.id]: e.target.value }))
                    }
                    placeholder={v.default !== undefined ? String(v.default) : ""}
                  />
                </label>
              ))}

              <label className="block text-[12px] font-medium text-ink-secondary">
                Browser Mode
                <select
                  value={executionMode}
                  onChange={(e) => setExecutionMode(e.target.value as ExecutionMode)}
                  className="mt-1 block h-9 rounded-input border border-border bg-app px-2.5 text-[12px] text-ink-primary"
                >
                  <option value="headed">Headed Chromium</option>
                  <option value="headless">Headless Chromium</option>
                </select>
              </label>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <label className="flex cursor-pointer items-center gap-2 text-[12px] text-ink-primary">
                <input
                  type="checkbox"
                  checked={userConfirmed}
                  onChange={(e) => setUserConfirmed(e.target.checked)}
                  data-testid="confirm-execution-checkbox"
                />
                <span>Confirm authorized run</span>
              </label>

              {executing && activeExec ? (
                <Button
                  variant="outline"
                  onClick={() => void handleCancelExecution()}
                >
                  <Square className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Cancel</span>
                </Button>
              ) : null}

              <Button
                disabled={!userConfirmed || executing}
                onClick={() => void handleExecute()}
                data-testid="run-workflow-btn"
              >
                {executing ? (
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                ) : (
                  <Play className="h-4 w-4" aria-hidden="true" />
                )}
                <span>{executing ? "Running..." : "Execute Workflow"}</span>
              </Button>
            </div>
          </div>
        )}
      </section>

      <Tabs defaultValue="canvas">
        <TabsList>
          <TabsTrigger value="canvas">Agentic Canvas</TabsTrigger>
          <TabsTrigger value="permissions">Permissions &amp; Config</TabsTrigger>
          <TabsTrigger value="json">Structured JSON</TabsTrigger>
        </TabsList>

        <TabsContent value="canvas" className="space-y-4">
          {activeExec?.summary ? (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-panel border border-border bg-surface px-4 py-3 text-[13px]">
              <div>
                <span className="font-semibold text-ink-primary">Summary: </span>
                <span className="text-ink-secondary">{activeExec.summary.summary_text}</span>
              </div>
              <Button variant="outline" size="sm" asChild>
                <Link href={`/executions/${encodeURIComponent(activeExec.execution_id)}`}>
                  <span>Inspect Full Execution</span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </Button>
            </div>
          ) : null}

          <AgentExecutionCanvas
            title="Agentic Execution Pipeline"
            nodeSpecs={EXECUTION_PIPELINE_NODES}
            events={execEvents}
            layoutSeed={`${workflow.definition.permissions.allowed_origins.join(",")}:${workflow.id}`}
          />

          {activeExec && activeExec.extracted_outputs.length > 0 ? (
            <div className="space-y-2">
              <h2 className="text-[14px] font-semibold text-ink-primary">
                Extracted Outputs
              </h2>
              {activeExec.extracted_outputs.map((out) => (
                <div
                  key={out.output_id}
                  className="rounded-panel border border-border bg-surface p-3.5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 text-[12px]">
                    <span className="font-semibold text-ink-primary">
                      {out.name} ({out.output_id})
                    </span>
                    <span className="font-mono text-[11px] text-ink-muted">
                      source: {out.source_url} · step {out.source_step_id}
                    </span>
                  </div>
                  <pre className="mt-2 max-h-60 overflow-auto rounded border border-border bg-app p-2.5 font-mono text-[11px] text-ink-secondary">
                    {JSON.stringify(out.value, null, 2)}
                  </pre>
                </div>
              ))}
            </div>
          ) : null}

          <section
            aria-label="Variable configuration"
            className="overflow-hidden rounded-panel border border-border bg-surface"
          >
            <button
              type="button"
              onClick={() => setVarConfigOpen((prev) => !prev)}
              data-testid="toggle-vars-section"
              className="flex w-full items-center justify-between px-4 py-3 text-left transition-surface hover:bg-hover"
            >
              <div className="flex items-center gap-2">
                {varConfigOpen ? (
                  <ChevronDown className="h-4 w-4 text-ink-muted" aria-hidden="true" />
                ) : (
                  <ChevronRight className="h-4 w-4 text-ink-muted" aria-hidden="true" />
                )}
                <span className="text-[14px] font-semibold text-ink-primary">
                  Variables &amp; Constants ({workflow.definition.inputs.length})
                </span>
              </div>
              <span className="text-[12px] text-ink-muted">
                {varConfigOpen ? "Hide editor" : "Edit defaults & promote constants"}
              </span>
            </button>

            {varConfigOpen ? (
              <div className="border-t border-border p-4">
                {workflow.definition.inputs.length === 0 ? (
                  <p className="text-[13px] text-ink-secondary">
                    No dynamic input variables declared. Expand Workflow Steps below to promote any constant step value into a reusable variable.
                  </p>
                ) : (
                  <div className="grid gap-3 md:grid-cols-2">
                    {workflow.definition.inputs.map((variable) => (
                      <div
                        key={variable.id}
                        className="space-y-2.5 rounded-button border border-border bg-app p-3.5"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <div>
                            <p className="text-[13px] font-semibold text-ink-primary">
                              {variable.name}
                            </p>
                            <p className="font-mono text-[11px] text-ink-muted">
                              {"{{inputs." + variable.id + "}}"} · {variable.type}
                            </p>
                          </div>
                          <Button
                            variant="ghost"
                            size="sm"
                            disabled={saving}
                            onClick={() => void handleConvertVariableToConstant(variable.id)}
                          >
                            Convert to Constant
                          </Button>
                        </div>
                        <div className="grid gap-2 sm:grid-cols-2">
                          <label className="text-[12px] text-ink-secondary">
                            Label
                            <Input
                              className="mt-1 h-8 text-[12px]"
                              defaultValue={variable.name}
                              onBlur={(e) => {
                                if (e.target.value && e.target.value !== variable.name) {
                                  void handleUpdateVariable({
                                    ...variable,
                                    name: e.target.value,
                                  });
                                }
                              }}
                            />
                          </label>
                          <label className="text-[12px] text-ink-secondary">
                            Default Value
                            <Input
                              className="mt-1 h-8 font-mono text-[12px]"
                              defaultValue={
                                variable.default !== null && variable.default !== undefined
                                  ? String(variable.default)
                                  : ""
                              }
                              onBlur={(e) => {
                                if (e.target.value !== String(variable.default ?? "")) {
                                  void handleUpdateVariable({
                                    ...variable,
                                    default: e.target.value,
                                  });
                                }
                              }}
                            />
                          </label>
                        </div>
                        {variable.detection_reason ? (
                          <p className="text-[11px] text-ink-muted">
                            {variable.detection_reason}
                          </p>
                        ) : null}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : null}
          </section>

          <section
            aria-label="Ordered workflow steps"
            className="overflow-hidden rounded-panel border border-border bg-surface"
          >
            <button
              type="button"
              onClick={() => setStepsOpen((prev) => !prev)}
              data-testid="toggle-steps-section"
              className="flex w-full items-center justify-between px-4 py-3 text-left transition-surface hover:bg-hover"
            >
              <div className="flex items-center gap-2">
                {stepsOpen ? (
                  <ChevronDown className="h-4 w-4 text-ink-muted" aria-hidden="true" />
                ) : (
                  <ChevronRight className="h-4 w-4 text-ink-muted" aria-hidden="true" />
                )}
                <span className="text-[14px] font-semibold text-ink-primary">
                  Workflow Steps ({workflow.definition.steps.length})
                </span>
              </div>
              <span className="text-[12px] text-ink-muted">
                {stepsOpen ? "Collapse steps" : "Inspect generated step list"}
              </span>
            </button>

            {stepsOpen ? (
              <div className="divide-y divide-border border-t border-border">
                {workflow.definition.steps.map((step, idx) => {
                  const rawVal = step.parameters.value ?? step.parameters.option_value;
                  const isConstantParam =
                    (step.type === "fill" || step.type === "select") &&
                    typeof rawVal === "string" &&
                    !rawVal.includes("{{");
                  return (
                    <div
                      key={step.id}
                      className="flex flex-col justify-between gap-2 px-4 py-3 sm:flex-row sm:items-center"
                    >
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-mono text-[11px] text-ink-muted">
                            {idx + 1}. {step.id}
                          </span>
                          <Badge variant="secondary">{step.type}</Badge>
                          <span className="text-[13px] font-medium text-ink-primary">
                            {step.name}
                          </span>
                        </div>
                        <p className="mt-0.5 text-[12px] text-ink-secondary">{step.intent}</p>
                        {Object.keys(step.parameters).length > 0 ? (
                          <p className="mt-1 truncate font-mono text-[11px] text-ink-muted">
                            params: {JSON.stringify(step.parameters)}
                          </p>
                        ) : null}
                      </div>
                      {isConstantParam ? (
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={saving}
                          onClick={() => void handlePromoteStepToVariable(step.id)}
                        >
                          Promote to Variable
                        </Button>
                      ) : null}
                    </div>
                  );
                })}
              </div>
            ) : null}
          </section>
        </TabsContent>

        <TabsContent value="permissions" className="space-y-4">
          <div className="rounded-panel border border-border bg-surface p-5">
            <div className="flex items-center gap-2 text-[14px] font-semibold text-ink-primary">
              <Shield className="h-4 w-4 text-accent-text" aria-hidden="true" />
              <span>Trusted Backend Permission Policy</span>
            </div>
            <pre className="mt-3 overflow-x-auto rounded border border-border bg-app p-3 font-mono text-[12px] text-ink-secondary">
              {JSON.stringify(workflow.definition.permissions, null, 2)}
            </pre>
          </div>
          <div className="rounded-panel border border-border bg-surface p-5">
            <p className="text-[14px] font-semibold text-ink-primary">
              Future Autonomous Configuration (Disabled in Phase 2)
            </p>
            <pre className="mt-3 overflow-x-auto rounded border border-border bg-app p-3 font-mono text-[12px] text-ink-secondary">
              {JSON.stringify(
                {
                  trigger_preferences: workflow.definition.trigger_preferences,
                  reporting: workflow.definition.reporting,
                  monitoring: workflow.definition.monitoring,
                },
                null,
                2
              )}
            </pre>
          </div>
        </TabsContent>

        <TabsContent value="json">
          <JsonPreview data={workflow} filename={`${workflow.id}.json`} />
        </TabsContent>
      </Tabs>
    </div>
  );
}
