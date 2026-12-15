"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  CheckSquare,
  Clock,
  Copy,
  Database,
  Eye,
  EyeOff,
  Globe,
  ListFilter,
  Loader2,
  MousePointerClick,
  Play,
  RotateCcw,
  Shield,
  ShieldCheck,
  Sparkles,
  Square,
  TextCursorInput,
  Trash2,
  X,
  XCircle,
} from "lucide-react";
import { AgentExecutionCanvas } from "@/components/canvas/agent-execution-canvas";
import { MonitorConfigDialog } from "@/components/monitoring/monitor-config-dialog";
import { RecoveryProgress } from "@/components/recovery/recovery-progress";
import { RecoveryReviewDialog } from "@/components/recovery/recovery-review-dialog";
import { JsonPreview } from "@/components/recordings/json-preview";
import { ErrorState } from "@/components/shared/error-state";
import { StudioStageIndicator } from "@/components/studio/studio-stage-indicator";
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
import type { PendingRecoveryApproval } from "@/types/phase3";
import type {
  WorkflowActionType,
  WorkflowInputVariable,
  WorkflowRecord,
  WorkflowStep,
} from "@/types/workflow";
import { cn } from "@/lib/utils";
import { WorkflowEditor, CompilerFeedback, ExtractionPreview } from "@/components/workflows/workflow-editor";
import { formatDurationMs, formatTimestamp } from "@/utils/format";

function getStepIcon(type: WorkflowActionType) {
  switch (type) {
    case "navigate":
      return Globe;
    case "fill":
    case "set_variable":
      return TextCursorInput;
    case "select":
      return ListFilter;
    case "check":
    case "uncheck":
    case "radio":
      return CheckSquare;
    case "extract":
      return Database;
    case "validate":
      return ShieldCheck;
    default:
      return MousePointerClick;
  }
}

function extractReferencedInputIds(step: WorkflowStep): string[] {
  const refs = new Set<string>();
  const serialized = JSON.stringify(step.parameters);
  const regex = /\{\{inputs\.([a-zA-Z0-9_]+)\}\}/g;
  let match = regex.exec(serialized);
  while (match !== null) {
    refs.add(match[1]);
    match = regex.exec(serialized);
  }
  return Array.from(refs);
}

function buildSafeVarId(step: WorkflowStep): string {
  const base = step.name
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
  return /^[a-z]/.test(base) ? base.slice(0, 32) : `input_${step.id}`;
}

function getLiveExecutionLabel(
  events: ExecutionEvent[],
  exec: ExecutionRecord | null
): string {
  const latest = events[events.length - 1];
  if (latest?.message) return latest.message;
  if (exec?.status === "queued") return "Preparing isolated Chromium browser session...";
  if (exec?.status === "running") return "Running approved browser actions...";
  return "Executing workflow...";
}

export function WorkflowDetailView({ workflowId }: { workflowId: string }) {
  const router = useRouter();
  const { notify } = useToast();
  const [workflow, setWorkflow] = useState<WorkflowRecord | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [editing, setEditing] = useState(false);
  const [activeTab, setActiveTab] = useState<string>("review");
  const tabInitializedRef = useRef(false);

  // Execution state
  const [runInputs, setRunInputs] = useState<Record<string, string | number | boolean>>({});
  const [executionMode, setExecutionMode] = useState<ExecutionMode>("headed");
  const [selfHealingEnabled, setSelfHealingEnabled] = useState(true);
  const [userConfirmed, setUserConfirmed] = useState(false);
  const [executing, setExecuting] = useState(false);
  const [execElapsedMs, setExecElapsedMs] = useState(0);
  const [activeExec, setActiveExec] = useState<ExecutionRecord | null>(null);
  const [execEvents, setExecEvents] = useState<ExecutionEvent[]>([]);
  const [pendingRecovery, setPendingRecovery] = useState<PendingRecoveryApproval | null>(null);
  const [submittingDecision, setSubmittingDecision] = useState(false);
  const [dismissedCompleteExecId, setDismissedCompleteExecId] = useState<string | null>(null);
  const [monitorDialogOpen, setMonitorDialogOpen] = useState(false);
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
      setSelfHealingEnabled(rec.definition.settings.self_healing ?? true);
      if (!tabInitializedRef.current) {
        tabInitializedRef.current = true;
        setActiveTab(rec.status === "approved" ? "run" : "review");
      }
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

  useEffect(() => {
    if (!executing) return;
    const started = Date.now();
    setExecElapsedMs(0);
    const interval = window.setInterval(() => {
      setExecElapsedMs(Date.now() - started);
    }, 250);
    return () => window.clearInterval(interval);
  }, [executing]);

  const showCompleteModal = Boolean(
    !executing &&
      activeExec &&
      activeExec.status !== "failed" &&
      activeExec.status !== "cancelled" &&
      activeExec.status !== "running" &&
      activeExec.status !== "queued" &&
      activeExec.status !== "awaiting_approval" &&
      dismissedCompleteExecId !== activeExec.execution_id
  );

  useEffect(() => {
    if (!showCompleteModal || !activeExec) return;
    const execId = activeExec.execution_id;
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") setDismissedCompleteExecId(execId);
    };
    window.addEventListener("keydown", handleEsc);
    return () => window.removeEventListener("keydown", handleEsc);
  }, [activeExec, showCompleteModal]);

  async function handleApprove() {
    if (!workflow) return;
    setSaving(true);
    try {
      const updated = await workflowsService.approve(workflow.id);
      setWorkflow(updated);
      setActiveTab("run");
      notify({ title: "Automation approved and ready to run", tone: "success" });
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
      setActiveTab("review");
      notify({ title: "Automation rejected", tone: "info" });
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
      notify({ title: "Duplicated automation into new draft", tone: "success" });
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
      notify({ title: "Automation deleted", tone: "success" });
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
      setRunInputs((prev) => ({
        ...prev,
        [updatedVar.id]:
          updatedVar.default !== undefined && updatedVar.default !== null
            ? updatedVar.default
            : prev[updatedVar.id] ?? "",
      }));
      notify({
        title:
          saved.status === "draft" && workflow.status === "approved"
            ? "Input updated (re-approval required)"
            : "Configurable input updated",
        tone: "success",
      });
    } catch (err) {
      notify({
        title: err instanceof Error ? err.message : "Failed to save input",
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
      notify({ title: `Converted '${variable.name}' into fixed value`, tone: "success" });
    } catch (err) {
      notify({
        title: err instanceof Error ? err.message : "Failed to convert input",
        tone: "error",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handlePromoteStepToVariable(step: WorkflowStep) {
    if (!workflow) return;
    setSaving(true);
    try {
      const varId = buildSafeVarId(step);
      const saved = await workflowsService.update(workflow.id, {
        promote_constant_step_id: step.id,
        promote_variable_id: varId,
        promote_variable_name: step.name,
      });
      setWorkflow(saved);
      notify({ title: "Added configurable input", tone: "success" });
    } catch (err) {
      notify({
        title: err instanceof Error ? err.message : "Failed to create input",
        tone: "error",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleRemoveProposedStep(stepToRemove: WorkflowStep) {
    if (!workflow || workflow.definition.steps.length <= 1) return;
    if (stepToRemove.id === workflow.definition.entry_step) {
      notify({
        title: "Cannot remove the opening entry step directly",
        tone: "error",
      });
      return;
    }

    const updatedSteps = workflow.definition.steps
      .filter((s) => s.id !== stepToRemove.id)
      .map((s) =>
        s.next_step === stepToRemove.id
          ? { ...s, next_step: stepToRemove.next_step ?? null }
          : s
      );

    const updatedOutputs = workflow.definition.outputs.filter(
      (out) => out.source_step_id !== stepToRemove.id
    );

    setSaving(true);
    try {
      const saved = await workflowsService.update(workflow.id, {
        steps: updatedSteps,
        outputs: updatedOutputs,
      });
      setWorkflow(saved);
      notify({
        title: `Removed proposed step "${stepToRemove.name}"`,
        tone: "success",
      });
    } catch (err) {
      notify({
        title: err instanceof Error ? err.message : "Could not remove proposed step",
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
    setActiveTab("run");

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
        self_healing: selfHealingEnabled,
        user_confirmed: userConfirmed,
      });
      setActiveExec(queued);
      setPendingRecovery(null);

      unsubRef.current?.();
      unsubRef.current = runEventsClient.subscribe(
        queued.run_id,
        (evt) => {
          setExecEvents((prev) =>
            prev.some((e) => e.id === evt.id) ? prev : [...prev, evt]
          );
          if (evt.event_type === "recovery.approval_requested") {
            void executionsService
              .getPendingRecovery(queued.execution_id)
              .then(setPendingRecovery)
              .catch(() => {});
          } else if (
            evt.event_type === "recovery.approval_received" ||
            evt.event_type === "recovery.rejected" ||
            evt.event_type === "recovery.succeeded" ||
            evt.event_type === "recovery.failed"
          ) {
            setPendingRecovery(null);
          }
        },
        () => {
          setPendingRecovery(null);
          void Promise.all([
            executionsService.getById(queued.execution_id),
            runEventsClient.getHistory(queued.run_id).catch(() => null),
          ])
            .then(([finalRec, fullHist]) => {
              if (fullHist && fullHist.length > 0) {
                setExecEvents(fullHist);
              }
              setActiveExec(finalRec);
              setExecuting(false);
              notify({
                title:
                  finalRec.status === "completed" || finalRec.status === "succeeded"
                    ? "Automation completed — Results ready"
                    : `Run finished: ${finalRec.status}`,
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
        title: err instanceof Error ? err.message : "Failed to start automation",
        tone: "error",
      });
    }
  }

  async function handleCancelExecution() {
    if (!activeExec) return;
    try {
      const cancelled = await executionsService.cancel(activeExec.execution_id);
      setActiveExec(cancelled);
      setPendingRecovery(null);
      setExecuting(false);
      notify({ title: "Execution cancelled", tone: "info" });
    } catch {
      setExecuting(false);
    }
  }

  async function handleRecoveryDecision(decision: "approve" | "reject" | "cancel") {
    if (!activeExec) return;
    setSubmittingDecision(true);
    try {
      await executionsService.submitRecoveryDecision(activeExec.execution_id, {
        decision,
      });
      setPendingRecovery(null);
      notify({
        title:
          decision === "approve"
            ? "Recovery approved — resuming browser run"
            : decision === "reject"
              ? "Recovery rejected"
              : "Execution cancelled",
        tone: decision === "approve" ? "success" : "info",
      });
    } catch (err) {
      notify({
        title: err instanceof Error ? err.message : "Could not submit recovery decision",
        tone: "error",
      });
    } finally {
      setSubmittingDecision(false);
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
  const inferredSteps = workflow.definition.steps.filter(
    (s) => s.source_event_ids.length === 0
  );
  const interpretationProposals =
    workflow.interpretation_json?.proposed_additional_actions ?? [];
  const hasProposedAdditions =
    workflow.proposed_actions_count > 0 ||
    inferredSteps.length > 0 ||
    interpretationProposals.length > 0;
  const inputsById = Object.fromEntries(
    workflow.definition.inputs.map((inp) => [inp.id, inp])
  );

  return (
    <div className="space-y-5">
      <div>
        <Link
          href="/workflows"
          className="inline-flex items-center gap-1.5 text-[13px] font-medium text-ink-secondary hover:text-ink-primary"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Back to Workflows</span>
        </Link>
      </div>

      <StudioStageIndicator
        activeStage={activeTab === "run" && isApproved ? "run" : "review"}
        completedStages={
          activeExec?.status === "completed" || activeExec?.status === "succeeded"
            ? ["record", "build", "review", "run"]
            : isApproved
              ? ["record", "build", "review"]
              : ["record", "build"]
        }
        recordingHref={
          workflow.source_recording_id
            ? `/recordings/${encodeURIComponent(workflow.source_recording_id)}`
            : null
        }
        statusLabel={
          executing
            ? "Running in browser..."
            : isApproved
              ? "Approved · Ready to run"
              : "Pending your review"
        }
      />

      <header className="space-y-3 border-b border-border pb-5">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
          <div className="min-w-0 space-y-1.5">
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="text-[28px] font-semibold leading-9 tracking-[-0.02em] text-ink-primary">
                {workflow.name}
              </h1>
              <Badge variant={isApproved ? "success" : "warning"}>
                {workflow.status}
              </Badge>
              <span className="text-[12px] text-ink-muted">
                v{workflow.version}
              </span>
            </div>
            {workflow.description ? (
              <p className="max-w-3xl text-[14px] text-ink-secondary">
                {workflow.description}
              </p>
            ) : null}
          </div>

          <div className="flex shrink-0 flex-wrap items-center gap-2">
            {!isApproved ? (
              <Button
                size="default"
                onClick={() => void handleApprove()}
                disabled={saving || editing || !workflow.validation_result.valid}
                data-testid="approve-workflow-btn"
              >
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                <span>Approve Automation</span>
              </Button>
            ) : activeTab !== "run" ? (
              <Button size="default" onClick={() => setActiveTab("run")}>
                <Play className="h-4 w-4" aria-hidden="true" />
                <span>Go to Run</span>
              </Button>
            ) : null}

            {isApproved ? (
              <Button
                variant="outline"
                size="sm"
                onClick={() => setMonitorDialogOpen(true)}
                data-testid="enable-monitoring-btn"
              >
                <Clock className="h-3.5 w-3.5 text-accent-text" aria-hidden="true" />
                <span>Enable Monitoring</span>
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
      </header>

      <Tabs value={activeTab} onValueChange={setActiveTab}>
        <TabsList className="h-auto max-w-full flex-wrap">
          <TabsTrigger value="review">
            Review ({workflow.definition.steps.length} actions)
          </TabsTrigger>
          <TabsTrigger value="run">Run &amp; Activity</TabsTrigger>
          <TabsTrigger value="json">Technical Details</TabsTrigger>
        </TabsList>

        <TabsContent value="review" className="space-y-6">
          <CompilerFeedback result={workflow.validation_result} />
          <WorkflowEditor workflow={workflow} onSaved={setWorkflow} onEditingChange={setEditing} />
          {workflow.definition.steps.filter(s => s.type === "extract").map(step => <div key={step.id} className="rounded-panel border border-border bg-surface p-4"><ExtractionPreview step={step} sample={activeExec?.workflow_version === workflow.version ? activeExec.extracted_outputs.find(out => out.output_id === step.parameters.output_key) : undefined} /></div>)}
          {/* 1. Configurable Inputs — prominent and visible by default */}
          <section
            aria-label="Configurable inputs"
            className="rounded-panel border border-border bg-surface p-5"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-[16px] font-semibold text-ink-primary">
                  Configurable Inputs ({workflow.definition.inputs.length})
                </h2>
                <p className="mt-0.5 text-[13px] text-ink-secondary">
                  Customize the values Echo asks for before running this automation.
                </p>
              </div>
            </div>

            {workflow.definition.inputs.length === 0 ? (
              <p className="mt-4 rounded-button border border-dashed border-border bg-app px-4 py-3 text-[13px] text-ink-secondary">
                No configurable inputs detected yet. You can turn any fixed text or selection inside Browser Actions below into a reusable input.
              </p>
            ) : (
              <div className="mt-4 grid gap-3.5 md:grid-cols-2">
                {workflow.definition.inputs.map((variable) => (
                  <div
                    key={variable.id}
                    className="space-y-3 rounded-panel border border-border bg-app p-4"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="text-[14px] font-semibold text-ink-primary">
                            {variable.name}
                          </span>
                          <Badge variant={variable.required ? "default" : "secondary"}>
                            {variable.required ? "Required" : "Optional"}
                          </Badge>
                        </div>
                        {variable.description || variable.detection_reason ? (
                          <p className="mt-1 text-[12px] text-ink-secondary">
                            {variable.description || variable.detection_reason}
                          </p>
                        ) : null}
                      </div>
                      <Button
                        variant="ghost"
                        size="sm"
                        disabled={saving}
                        onClick={() => void handleConvertVariableToConstant(variable.id)}
                      >
                        Make fixed
                      </Button>
                    </div>

                    <div className="grid gap-2.5 sm:grid-cols-2">
                      <label className="text-[12px] font-medium text-ink-secondary">
                        Display Label
                        <Input
                          className="mt-1 h-9 text-[13px]"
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
                      <label className="text-[12px] font-medium text-ink-secondary">
                        Default Value
                        <Input
                          className="mt-1 h-9 text-[13px]"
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

                    {variable.enum_values && variable.enum_values.length > 0 ? (
                      <p className="text-[12px] text-ink-muted">
                        Options: {variable.enum_values.join(", ")}
                      </p>
                    ) : null}
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* 2. Agent-Proposed Additions — concrete breakdown instead of vague warning */}
          {hasProposedAdditions ? (
            <section
              aria-label="Agent-proposed additions"
              data-testid="proposed-additions-section"
              className="rounded-panel border border-[var(--status-warning-border)] bg-[var(--status-warning-bg)] p-5"
            >
              <div className="flex items-start gap-2.5">
                <Sparkles
                  className="mt-0.5 h-4 w-4 shrink-0 text-status-warning"
                  aria-hidden="true"
                />
                <div className="min-w-0 flex-1 space-y-3">
                  <div>
                    <h2 className="text-[15px] font-semibold text-ink-primary">
                      Suggested additions by Echo
                    </h2>
                    <p className="mt-0.5 text-[13px] text-ink-secondary">
                      These actions were inferred rather than directly clicked in your recording so Echo can verify results or collect structured data.
                    </p>
                  </div>

                  <div className="space-y-2.5">
                    {inferredSteps.map((step) => {
                      const isRemovable =
                        workflow.definition.steps.length > 1 &&
                        step.id !== workflow.definition.entry_step;
                      return (
                        <div
                          key={step.id}
                          className="flex flex-col justify-between gap-3 rounded-button border border-border bg-surface p-3.5 sm:flex-row sm:items-center"
                        >
                          <div className="min-w-0 space-y-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="text-[13.5px] font-semibold text-ink-primary">
                                {step.name}
                              </span>
                              <Badge variant="warning">Inferred</Badge>
                              <Badge variant="secondary">{step.type}</Badge>
                            </div>
                            <p className="text-[12.5px] text-ink-secondary">
                              {step.intent}
                            </p>
                            <p className="text-[11.5px] text-ink-muted">
                              Scope: {workflow.definition.permissions.allowed_origins.join(", ")}
                              {step.parameters.output_key
                                ? ` · Output: ${step.parameters.output_key}`
                                : ""}
                              {step.parameters.collection_selector
                                ? ` · Selector: ${step.parameters.collection_selector}`
                                : ""}
                            </p>
                          </div>
                          {isRemovable ? (
                            <Button
                              variant="outline"
                              size="sm"
                              disabled={saving}
                              onClick={() => void handleRemoveProposedStep(step)}
                            >
                              Remove addition
                            </Button>
                          ) : null}
                        </div>
                      );
                    })}

                    {inferredSteps.length === 0 &&
                      interpretationProposals.map((proposal, i) => (
                        <div
                          key={`${proposal}-${i}`}
                          className="rounded-button border border-border bg-surface p-3.5 text-[13px] text-ink-primary"
                        >
                          <div className="flex items-center gap-2">
                            <AlertTriangle
                              className="h-3.5 w-3.5 text-status-warning"
                              aria-hidden="true"
                            />
                            <span className="font-medium">{proposal}</span>
                          </div>
                        </div>
                      ))}
                  </div>
                </div>
              </div>
            </section>
          ) : null}

          {/* 3. Actual Browser Actions — open by default */}
          <section
            aria-label="Browser actions"
            className="rounded-panel border border-border bg-surface"
          >
            <div className="border-b border-border px-5 py-3.5">
              <h2 className="text-[16px] font-semibold text-ink-primary">
                Browser Actions ({workflow.definition.steps.length})
              </h2>
              <p className="mt-0.5 text-[13px] text-ink-secondary">
                Ordered browser steps Echo will perform in Chromium.
              </p>
            </div>

            <ol className="divide-y divide-border" data-testid="browser-actions-list">
              {workflow.definition.steps.map((step, idx) => {
                const Icon = getStepIcon(step.type);
                const referencedIds = extractReferencedInputIds(step);
                const rawVal = step.parameters.value ?? step.parameters.option_value;
                const isConstantParam =
                  (step.type === "fill" || step.type === "select") &&
                  typeof rawVal === "string" &&
                  !rawVal.includes("{{");
                const isInferred = step.source_event_ids.length === 0;

                return (
                  <li key={step.id} className="px-5 py-3.5">
                    <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
                      <div className="flex min-w-0 items-start gap-3">
                        <span className="mt-0.5 inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full border border-border bg-elevated font-mono text-[11px] font-semibold tabular-nums text-ink-secondary">
                          {idx + 1}
                        </span>
                        <span className="mt-0.5 inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-button border border-border bg-app text-ink-secondary">
                          <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                        </span>
                        <div className="min-w-0 space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-[14px] font-semibold text-ink-primary">
                              {step.name}
                            </span>
                            {isInferred ? (
                              <Badge variant="warning">Suggested</Badge>
                            ) : null}
                            {referencedIds.map((refId) => (
                              <Badge key={refId} variant="default">
                                Uses input: {inputsById[refId]?.name || refId}
                              </Badge>
                            ))}
                          </div>
                          <p className="text-[13px] text-ink-secondary">{step.intent}</p>
                          {step.expected_outcomes.length > 0 ? (
                            <p className="text-[12px] text-ink-muted">
                              Expects: {step.expected_outcomes.map((o) => o.type.replaceAll("_", " ")).join(", ")}
                            </p>
                          ) : null}

                          <details className="pt-1">
                            <summary className="cursor-pointer text-[12px] font-medium text-ink-muted hover:text-ink-primary">
                              Technical selector &amp; parameters
                            </summary>
                            <div className="mt-2 space-y-1.5 rounded-button border border-border bg-app p-3 font-mono text-[11.5px] text-ink-secondary">
                              <div>
                                action: {step.type} · id: {step.id}
                              </div>
                              {step.target?.accessible_name ? (
                                <div>
                                  target: {step.target.role || step.target.tag_name || "element"} &quot;{step.target.accessible_name}&quot;
                                </div>
                              ) : null}
                              {Object.keys(step.parameters).length > 0 ? (
                                <pre className="overflow-x-auto text-[11px]">
                                  {JSON.stringify(step.parameters, null, 2)}
                                </pre>
                              ) : null}
                            </div>
                          </details>
                        </div>
                      </div>

                      {isConstantParam ? (
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={saving}
                          onClick={() => void handlePromoteStepToVariable(step)}
                        >
                          Make Input
                        </Button>
                      ) : null}
                    </div>
                  </li>
                );
              })}
            </ol>
          </section>

          {/* 4. Expected Outputs & Permissions Summary */}
          <div className="grid gap-4 lg:grid-cols-2">
            <section className="rounded-panel border border-border bg-surface p-5">
              <h2 className="text-[15px] font-semibold text-ink-primary">
                Expected Outputs ({workflow.definition.outputs.length})
              </h2>
              {workflow.definition.outputs.length === 0 ? (
                <p className="mt-2 text-[13px] text-ink-secondary">
                  This automation completes browser steps without structured data extraction.
                </p>
              ) : (
                <ul className="mt-3 space-y-2">
                  {workflow.definition.outputs.map((out) => (
                    <li
                      key={out.id}
                      className="rounded-button border border-border bg-app px-3.5 py-2.5 text-[13px]"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-medium text-ink-primary">{out.name}</span>
                        <Badge variant="secondary">{out.type}</Badge>
                      </div>
                      {out.description ? (
                        <p className="mt-1 text-[12px] text-ink-secondary">{out.description}</p>
                      ) : null}
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="rounded-panel border border-border bg-surface p-5">
              <div className="flex items-center gap-2">
                <Shield className="h-4 w-4 text-accent-text" aria-hidden="true" />
                <h2 className="text-[15px] font-semibold text-ink-primary">
                  Authorized Scope
                </h2>
              </div>
              <dl className="mt-3 space-y-2 text-[13px]">
                <div className="flex items-start justify-between gap-3">
                  <dt className="text-ink-secondary">Allowed websites</dt>
                  <dd className="text-right font-mono text-[12px] text-ink-primary">
                    {workflow.definition.permissions.allowed_origins.join(", ")}
                  </dd>
                </div>
                <div className="flex items-start justify-between gap-3">
                  <dt className="text-ink-secondary">External navigation</dt>
                  <dd className="text-ink-primary">
                    {workflow.definition.permissions.allow_external_navigation
                      ? "Permitted"
                      : "Blocked"}
                  </dd>
                </div>
                <div className="flex items-start justify-between gap-3">
                  <dt className="text-ink-secondary">Execution approval</dt>
                  <dd className="text-ink-primary">Required before running</dd>
                </div>
              </dl>
            </section>
          </div>
        </TabsContent>

        <TabsContent value="run" className="space-y-5">
          {!isApproved ? (
            <div className="flex flex-wrap items-center justify-between gap-4 rounded-panel border border-[var(--status-warning-border)] bg-[var(--status-warning-bg)] px-5 py-4 text-[13px]">
              <div>
                <p className="font-semibold text-ink-primary">
                  Review required before running
                </p>
                <p className="mt-0.5 text-ink-secondary">
                  Review the browser actions and configurable inputs in the Review tab, then click Approve Automation to enable execution.
                </p>
              </div>
              <Button variant="outline" size="sm" onClick={() => setActiveTab("review")}>
                <span>Review Actions</span>
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Button>
            </div>
          ) : (
            <section
              aria-label="Run configuration"
              className="rounded-panel border border-[var(--accent-border)] bg-surface p-5 space-y-4"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="text-[16px] font-semibold text-ink-primary">
                    Run Configuration
                  </h2>
                  <p className="mt-0.5 text-[13px] text-ink-secondary">
                    Runs only against{" "}
                    <span className="font-mono text-ink-primary">
                      {workflow.definition.permissions.allowed_origins.join(", ")}
                    </span>
                    .
                  </p>
                </div>
              </div>

              {workflow.definition.inputs.length > 0 ? (
                <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-3">
                  {workflow.definition.inputs.map((v) => (
                    <label
                      key={v.id}
                      className="block space-y-1 text-[13px] font-medium text-ink-primary"
                    >
                      <span>
                        {v.name} {v.required ? "*" : ""}
                      </span>
                      {v.description ? (
                        <span className="block text-[11.5px] font-normal text-ink-secondary">
                          {v.description}
                        </span>
                      ) : null}
                      <Input
                        className="h-9 text-[13px]"
                        value={String(runInputs[v.id] ?? "")}
                        onChange={(e) =>
                          setRunInputs((prev) => ({ ...prev, [v.id]: e.target.value }))
                        }
                        placeholder={v.default !== undefined ? String(v.default) : ""}
                      />
                    </label>
                  ))}
                </div>
              ) : null}

              <div className="grid gap-3 sm:grid-cols-2">
                <button
                  type="button"
                  onClick={() => setExecutionMode("headed")}
                  className={cn(
                    "flex items-start gap-3 rounded-button border p-3 text-left transition-surface",
                    executionMode === "headed"
                      ? "border-[var(--accent-border)] bg-[var(--accent-subtle)]"
                      : "border-border bg-app hover:bg-hover"
                  )}
                >
                  <Eye
                    className={cn(
                      "mt-0.5 h-4 w-4 shrink-0",
                      executionMode === "headed" ? "text-accent-text" : "text-ink-muted"
                    )}
                    aria-hidden="true"
                  />
                  <div>
                    <p className="text-[13px] font-semibold text-ink-primary">
                      Watch browser
                    </p>
                    <p className="text-[12px] text-ink-secondary">
                      Open Chromium visibly so you can watch each step execute.
                    </p>
                  </div>
                </button>

                <button
                  type="button"
                  onClick={() => setExecutionMode("headless")}
                  className={cn(
                    "flex items-start gap-3 rounded-button border p-3 text-left transition-surface",
                    executionMode === "headless"
                      ? "border-[var(--accent-border)] bg-[var(--accent-subtle)]"
                      : "border-border bg-app hover:bg-hover"
                  )}
                >
                  <EyeOff
                    className={cn(
                      "mt-0.5 h-4 w-4 shrink-0",
                      executionMode === "headless" ? "text-accent-text" : "text-ink-muted"
                    )}
                    aria-hidden="true"
                  />
                  <div>
                    <p className="text-[13px] font-semibold text-ink-primary">
                      Run in background
                    </p>
                    <p className="text-[12px] text-ink-secondary">
                      Execute Chromium invisibly without opening a browser window.
                    </p>
                  </div>
                </button>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-3.5">
                <div className="flex flex-wrap items-center gap-4">
                  <label className="flex cursor-pointer items-center gap-2 text-[13px] text-ink-primary">
                    <input
                      type="checkbox"
                      checked={userConfirmed}
                      onChange={(e) => setUserConfirmed(e.target.checked)}
                      data-testid="confirm-execution-checkbox"
                    />
                    <span>Confirm running on the authorized site</span>
                  </label>

                  <label className="flex cursor-pointer items-center gap-2 text-[12.5px] text-ink-secondary">
                    <input
                      type="checkbox"
                      checked={selfHealingEnabled}
                      onChange={(e) => setSelfHealingEnabled(e.target.checked)}
                      data-testid="self-healing-checkbox"
                    />
                    <span>Three-tier self-healing</span>
                  </label>
                </div>

                <div className="flex items-center gap-2">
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
                    <span>{executing ? "Running Automation..." : "Run Automation"}</span>
                  </Button>
                </div>
              </div>
            </section>
          )}

          {executing ? (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-panel border border-[var(--accent-border)] bg-[var(--accent-subtle)] px-4 py-3 text-[13px]">
              <div className="flex items-center gap-2.5">
                <Loader2
                  className="h-4 w-4 shrink-0 animate-spin text-accent-text"
                  aria-hidden="true"
                />
                <span className="font-medium text-ink-primary">
                  {getLiveExecutionLabel(execEvents, activeExec)}
                </span>
              </div>
              <span className="font-mono text-[12px] tabular-nums text-ink-secondary">
                {activeExec
                  ? `${activeExec.completed_step_count}/${activeExec.total_steps} steps · `
                  : ""}
                {formatDurationMs(execElapsedMs)}
              </span>
            </div>
          ) : null}

          <RecoveryProgress events={execEvents} />

          <RecoveryReviewDialog
            pending={pendingRecovery}
            submitting={submittingDecision}
            onDecision={(d) => void handleRecoveryDecision(d)}
          />

          {activeExec?.status === "failed" ? (
            <section
              aria-label="Execution failure summary"
              className="rounded-panel border border-[var(--status-error-border)] bg-[var(--status-error-bg)] p-4 text-[13px]"
            >
              <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
                <div className="space-y-1">
                  <div className="flex items-center gap-2 font-semibold text-status-error">
                    <XCircle className="h-4 w-4" aria-hidden="true" />
                    <span>
                      Execution stopped
                      {activeExec.failed_step_id
                        ? ` at step ${activeExec.failed_step_id}`
                        : ""}
                    </span>
                  </div>
                  <p className="text-ink-primary">
                    {activeExec.error_summary ||
                      "One of the browser actions did not complete as expected."}
                  </p>
                  <p className="text-[12px] text-ink-secondary">
                    Completed {activeExec.completed_step_count} of {activeExec.total_steps} steps.
                  </p>
                </div>
                <div className="flex shrink-0 flex-wrap items-center gap-2">
                  <Button variant="outline" size="sm" asChild>
                    <Link href={`/executions/${encodeURIComponent(activeExec.execution_id)}`}>
                      Inspect Failure
                    </Link>
                  </Button>
                  <Button variant="outline" size="sm" onClick={() => setActiveTab("review")}>
                    Review Workflow
                  </Button>
                  <Button
                    size="sm"
                    disabled={!userConfirmed || executing}
                    onClick={() => void handleExecute()}
                  >
                    <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Retry</span>
                  </Button>
                </div>
              </div>
            </section>
          ) : null}

          {activeExec?.summary && activeExec.status !== "failed" ? (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-panel border border-[var(--status-success-border)] bg-[var(--status-success-bg)] px-4 py-3.5 text-[13.5px]">
              <div className="flex items-center gap-2.5">
                <CheckCircle2
                  className="h-4 w-4 shrink-0 text-status-success"
                  aria-hidden="true"
                />
                <span className="font-medium text-ink-primary">
                  Completed {activeExec.completed_step_count} of {activeExec.total_steps} steps in{" "}
                  <span className="tabular-nums">{formatDurationMs(activeExec.duration_ms)}</span>
                </span>
              </div>
              <Button size="sm" asChild data-testid="view-results-report-btn">
                <Link href={`/executions/${encodeURIComponent(activeExec.execution_id)}`}>
                  <span>View Report &amp; Results</span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </Button>
            </div>
          ) : null}

          <AgentExecutionCanvas
            title="Execution Activity"
            pipelineMode="execution"
            nodeSpecs={EXECUTION_PIPELINE_NODES}
            events={execEvents}
            defaultViewMode="simplified"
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
        </TabsContent>

        <TabsContent value="json" className="space-y-4">
          <div className="grid divide-y divide-border overflow-hidden rounded-panel border border-border bg-surface text-[12px] sm:grid-cols-2 sm:divide-x sm:divide-y-0 lg:grid-cols-4">
            <div className="px-4 py-3">
              <span className="block text-[11px] text-ink-muted">Workflow ID</span>
              <span className="font-mono text-ink-primary">{workflow.id}</span>
            </div>
            <div className="px-4 py-3">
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
            <div className="px-4 py-3">
              <span className="block text-[11px] text-ink-muted">Approved Hash</span>
              <span className="block truncate font-mono text-ink-primary">
                {workflow.approval_hash || "Unapproved"}
              </span>
            </div>
            <div className="px-4 py-3">
              <span className="block text-[11px] text-ink-muted">Last Updated</span>
              <span className="font-mono tabular-nums text-ink-primary">
                {formatTimestamp(workflow.updated_at)}
              </span>
            </div>
          </div>

          <div className="rounded-panel border border-border bg-surface p-5">
            <div className="flex items-center gap-2 text-[14px] font-semibold text-ink-primary">
              <Shield className="h-4 w-4 text-accent-text" aria-hidden="true" />
              <span>Trusted Backend Permission Policy</span>
            </div>
            <pre className="mt-3 overflow-x-auto rounded border border-border bg-app p-3 font-mono text-[12px] text-ink-secondary">
              {JSON.stringify(workflow.definition.permissions, null, 2)}
            </pre>
          </div>

          <JsonPreview data={workflow} filename={`${workflow.id}.json`} />
        </TabsContent>
      </Tabs>

      <MonitorConfigDialog
        open={monitorDialogOpen}
        workflow={workflow}
        defaultInputs={runInputs}
        onClose={() => setMonitorDialogOpen(false)}
        onSaved={(mon) => router.push(`/monitoring/${encodeURIComponent(mon.id)}`)}
      />

      {showCompleteModal && activeExec ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="execution-complete-title"
          data-testid="execution-complete-dialog"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/55 p-4 backdrop-blur-sm"
        >
          <div className="w-full max-w-lg space-y-5 rounded-modal border border-strong bg-surface/95 p-6 shadow-2xl backdrop-blur-md">
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-3">
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-panel border border-[var(--status-success-border)] bg-[var(--status-success-bg)] text-status-success">
                  <CheckCircle2 className="h-5 w-5" aria-hidden="true" />
                </span>
                <div>
                  <h2
                    id="execution-complete-title"
                    className="text-[20px] font-semibold tracking-[-0.01em] text-ink-primary"
                  >
                    Automation Complete
                  </h2>
                  <p className="text-[13px] text-ink-secondary">{activeExec.workflow_name}</p>
                </div>
              </div>
              <button
                type="button"
                aria-label="Close completion summary"
                onClick={() => setDismissedCompleteExecId(activeExec.execution_id)}
                className="rounded-button p-1.5 text-ink-muted hover:bg-hover hover:text-ink-primary"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>

            <div className="grid grid-cols-3 divide-x divide-border overflow-hidden rounded-button border border-border bg-app">
              <div className="px-4 py-3">
                <span className="block text-[11px] font-medium uppercase tracking-wide text-ink-muted">
                  Steps
                </span>
                <span className="mt-0.5 block text-[18px] font-semibold tabular-nums text-ink-primary">
                  {activeExec.completed_step_count} / {activeExec.total_steps}
                </span>
              </div>
              <div className="px-4 py-3">
                <span className="block text-[11px] font-medium uppercase tracking-wide text-ink-muted">
                  Duration
                </span>
                <span className="mt-0.5 block text-[18px] font-semibold tabular-nums text-ink-primary">
                  {formatDurationMs(activeExec.duration_ms)}
                </span>
              </div>
              <div className="px-4 py-3">
                <span className="block text-[11px] font-medium uppercase tracking-wide text-ink-muted">
                  Outputs
                </span>
                <span className="mt-0.5 block text-[18px] font-semibold tabular-nums text-ink-primary">
                  {activeExec.extracted_outputs.length}
                </span>
              </div>
            </div>

            {Object.keys(activeExec.sanitized_inputs).length > 0 ? (
              <div className="flex flex-wrap items-center gap-2 text-[12.5px]">
                <span className="font-medium text-ink-muted">Inputs:</span>
                {Object.entries(activeExec.sanitized_inputs).map(([k, v]) => (
                  <span
                    key={k}
                    className="rounded-button border border-border bg-app px-2.5 py-1 text-ink-primary"
                  >
                    <span className="text-ink-secondary">{k.replaceAll("_", " ")}: </span>
                    <span className="font-medium">{String(v)}</span>
                  </span>
                ))}
              </div>
            ) : null}

            <div className="flex flex-col-reverse gap-2.5 pt-1 sm:flex-row sm:items-center sm:justify-end">
              <Button
                variant="outline"
                size="lg"
                onClick={() => setDismissedCompleteExecId(activeExec.execution_id)}
              >
                Stay on Canvas
              </Button>
              <Button size="lg" asChild data-testid="modal-view-results-btn">
                <Link href={`/executions/${encodeURIComponent(activeExec.execution_id)}`}>
                  <span>View Report &amp; Results</span>
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
              </Button>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
