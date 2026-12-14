"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  RotateCcw,
  Square,
  XCircle,
} from "lucide-react";
import { AgentExecutionCanvas } from "@/components/canvas/agent-execution-canvas";
import { RecoveryProgress } from "@/components/recovery/recovery-progress";
import { RecoveryReviewDialog } from "@/components/recovery/recovery-review-dialog";
import { RecoverySummaryPanel } from "@/components/recovery/recovery-summary";
import { JsonPreview } from "@/components/recordings/json-preview";
import { ReportView } from "@/components/reports/report-view";
import { ComparisonResultPanel } from "@/components/results/comparison-result";
import { ResultRenderer } from "@/components/results/result-renderer";
import { ErrorState } from "@/components/shared/error-state";
import { StudioStageIndicator } from "@/components/studio/studio-stage-indicator";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast";
import { executionsService } from "@/services/executions-service";
import { runEventsClient } from "@/services/run-events-client";
import { EXECUTION_PIPELINE_NODES, type ExecutionEvent } from "@/types/events";
import type { ExecutionRecord } from "@/types/execution";
import type {
  ExecutionReport,
  PendingRecoveryApproval,
  RecoveryAttemptRecord,
  SnapshotComparisonResult,
} from "@/types/phase3";
import { formatDurationMs, formatTimestamp } from "@/utils/format";

export function ExecutionDetailView({ executionId }: { executionId: string }) {
  const { notify } = useToast();
  const [execution, setExecution] = useState<ExecutionRecord | null>(null);
  const [events, setEvents] = useState<ExecutionEvent[]>([]);
  const [recoveryAttempts, setRecoveryAttempts] = useState<RecoveryAttemptRecord[]>([]);
  const [pendingRecovery, setPendingRecovery] = useState<PendingRecoveryApproval | null>(null);
  const [submittingDecision, setSubmittingDecision] = useState(false);
  const [comparison, setComparison] = useState<SnapshotComparisonResult | null>(null);
  const [report, setReport] = useState<ExecutionReport | null>(null);
  const [reportLoading, setReportLoading] = useState(false);
  const [reportGenerating, setReportGenerating] = useState(false);
  const [reportError, setReportError] = useState<string | null>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [detailsOpen, setDetailsOpen] = useState(false);

  const loadPhase3Artifacts = useCallback(async (execId: string) => {
    setReportLoading(true);
    setReportError(null);
    const [recRes, cmpRes, rptRes, pendingRes] = await Promise.allSettled([
      executionsService.getRecoveryAttempts(execId),
      executionsService.getComparison(execId),
      executionsService.getReport(execId),
      executionsService.getPendingRecovery(execId),
    ]);

    if (recRes.status === "fulfilled") setRecoveryAttempts(recRes.value);
    if (cmpRes.status === "fulfilled") setComparison(cmpRes.value);
    if (pendingRes.status === "fulfilled") setPendingRecovery(pendingRes.value);
    if (rptRes.status === "fulfilled") {
      setReport(rptRes.value);
    } else {
      setReportError("Report could not be loaded.");
    }
    setReportLoading(false);
  }, []);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const rec = await executionsService.getById(executionId);
      setExecution(rec);
      const hist = await runEventsClient.getHistory(rec.run_id);
      setEvents(hist);
      if (rec.status !== "running" && rec.status !== "queued") {
        void loadPhase3Artifacts(rec.execution_id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load execution.");
    } finally {
      setLoading(false);
    }
  }, [executionId, loadPhase3Artifacts]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  useEffect(() => {
    if (!execution) return;
    if (execution.status !== "running" && execution.status !== "queued") {
      return;
    }
    const unsub = runEventsClient.subscribe(
      execution.run_id,
      (evt) => {
        setEvents((prev) =>
          prev.some((e) => e.id === evt.id) ? prev : [...prev, evt]
        );
        if (evt.event_type === "recovery.approval_requested") {
          void executionsService
            .getPendingRecovery(execution.execution_id)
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
        void Promise.all([
          executionsService.getById(execution.execution_id),
          runEventsClient.getHistory(execution.run_id).catch(() => null),
        ]).then(([finalRec, fullHist]) => {
          if (fullHist && fullHist.length > 0) {
            setEvents(fullHist);
          }
          setExecution(finalRec);
          void loadPhase3Artifacts(finalRec.execution_id);
        });
      }
    );
    return () => unsub();
  }, [execution?.execution_id, execution?.run_id, execution?.status, loadPhase3Artifacts]);

  async function handleCancel() {
    if (!execution) return;
    const updated = await executionsService.cancel(execution.execution_id);
    setExecution(updated);
    setPendingRecovery(null);
  }

  async function handleRecoveryDecision(decision: "approve" | "reject" | "cancel") {
    if (!execution) return;
    setSubmittingDecision(true);
    try {
      await executionsService.submitRecoveryDecision(execution.execution_id, { decision });
      setPendingRecovery(null);
      notify({
        title:
          decision === "approve"
            ? "Recovery approved — resuming automation"
            : decision === "reject"
              ? "Recovery rejected"
              : "Execution cancelled",
        tone: decision === "approve" ? "success" : "info",
      });
    } catch (err) {
      notify({
        title: err instanceof Error ? err.message : "Could not submit decision",
        tone: "error",
      });
    } finally {
      setSubmittingDecision(false);
    }
  }

  async function handleGenerateAiReport(regenerate: boolean) {
    if (!execution) return;
    setReportGenerating(true);
    setReportError(null);
    try {
      const next = await executionsService.generateReport(execution.execution_id, {
        mode: "ai",
        regenerate,
      });
      setReport(next);
      notify({
        title:
          next.generation_mode === "ai"
            ? "Reporter Agent generated report"
            : "Saved deterministic fallback report",
        tone: next.generation_mode === "ai" ? "success" : "info",
      });
    } catch (err) {
      setReportError(err instanceof Error ? err.message : "Report generation failed.");
    } finally {
      setReportGenerating(false);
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

  if (error || !execution) {
    return (
      <ErrorState
        title="Unable to load execution"
        message={error || "Execution not found."}
        onRetry={() => void loadData()}
      />
    );
  }

  const isRunning = execution.status === "running" || execution.status === "queued";
  const isSucceeded = execution.status === "completed" || execution.status === "succeeded";

  return (
    <div className="space-y-5">
      <div>
        <Link
          href="/executions"
          className="inline-flex items-center gap-1.5 text-[13px] font-medium text-ink-secondary hover:text-ink-primary"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Back to Executions</span>
        </Link>
      </div>

      <StudioStageIndicator
        activeStage={isRunning ? "run" : "results"}
        completedStages={
          isSucceeded
            ? ["record", "build", "review", "run", "results"]
            : ["record", "build", "review", "run"]
        }
        workflowHref={`/workflows/${encodeURIComponent(execution.workflow_id)}`}
        statusLabel={
          isRunning
            ? "Running in Chromium..."
            : isSucceeded
              ? "Results ready"
              : `Status: ${execution.status}`
        }
      />

      <header className="space-y-4 border-b border-border pb-5">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="text-[28px] font-semibold leading-9 tracking-[-0.02em] text-ink-primary">
                {execution.workflow_name}
              </h1>
              <Badge
                variant={
                  isSucceeded
                    ? "success"
                    : execution.status === "failed"
                      ? "destructive"
                      : "warning"
                }
              >
                {execution.status}
              </Badge>
            </div>
            <p className="mt-1 text-[13px] text-ink-secondary">
              {execution.execution_mode === "headed" ? "Watch browser" : "Run in background"} ·{" "}
              <span className="tabular-nums">
                {execution.completed_step_count}/{execution.total_steps} steps
              </span>{" "}
              · <span className="tabular-nums">{formatDurationMs(execution.duration_ms)}</span> ·{" "}
              {formatTimestamp(execution.completed_at || execution.started_at)}
              <button
                type="button"
                onClick={() => setDetailsOpen((prev) => !prev)}
                className="ml-3 inline-flex items-center gap-1 rounded-button px-1.5 py-0.5 text-[12px] text-ink-muted hover:bg-hover hover:text-ink-primary"
              >
                {detailsOpen ? (
                  <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                ) : (
                  <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                <span>Technical metadata</span>
              </button>
            </p>
          </div>

          <div className="flex items-center gap-2">
            {isRunning ? (
              <Button variant="outline" size="sm" onClick={() => void handleCancel()}>
                <Square className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Cancel Execution</span>
              </Button>
            ) : (
              <Button size="sm" asChild>
                <Link href={`/workflows/${encodeURIComponent(execution.workflow_id)}`}>
                  <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Run Again</span>
                </Link>
              </Button>
            )}
            <Button variant="outline" size="sm" asChild>
              <Link href={`/workflows/${encodeURIComponent(execution.workflow_id)}`}>
                Review Automation
              </Link>
            </Button>
          </div>
        </div>

        {detailsOpen ? (
          <div className="grid divide-y divide-border overflow-hidden rounded-panel border border-border bg-surface text-[12px] sm:grid-cols-2 sm:divide-x sm:divide-y-0 lg:grid-cols-5">
            <div className="px-4 py-2.5">
              <span className="block text-[11px] text-ink-muted">Execution ID</span>
              <span className="font-mono text-ink-primary">{execution.execution_id}</span>
            </div>
            <div className="px-4 py-2.5">
              <span className="block text-[11px] text-ink-muted">Trigger / Mode</span>
              <span className="font-mono text-ink-primary">
                {execution.trigger_type} · {execution.execution_mode}
              </span>
            </div>
            <div className="px-4 py-2.5">
              <span className="block text-[11px] text-ink-muted">Validation</span>
              <span className="font-mono text-ink-primary">{execution.validation_status}</span>
            </div>
            <div className="px-4 py-2.5">
              <span className="block text-[11px] text-ink-muted">Duration</span>
              <span className="font-mono tabular-nums text-ink-primary">
                {formatDurationMs(execution.duration_ms)}
              </span>
            </div>
            <div className="px-4 py-2.5">
              <span className="block text-[11px] text-ink-muted">Snapshot</span>
              <span className="font-mono text-ink-primary">
                {execution.snapshot_id || "None"}
              </span>
            </div>
          </div>
        ) : null}
      </header>

      <RecoveryProgress events={events} />

      <RecoveryReviewDialog
        pending={pendingRecovery}
        submitting={submittingDecision}
        onDecision={(d) => void handleRecoveryDecision(d)}
      />

      <Tabs defaultValue="results">
        <TabsList>
          <TabsTrigger value="results">Results &amp; Report</TabsTrigger>
          <TabsTrigger value="canvas">Agent Activity</TabsTrigger>
          <TabsTrigger value="steps">
            Step Results ({execution.step_results.length})
          </TabsTrigger>
          <TabsTrigger value="json">Technical &amp; JSON</TabsTrigger>
        </TabsList>

        <TabsContent value="results" className="space-y-6">
          <section
            aria-label="At-a-glance run highlights"
            data-testid="execution-highlights-strip"
            className="grid divide-y divide-border overflow-hidden rounded-panel border border-border bg-surface sm:grid-cols-2 sm:divide-x sm:divide-y-0 lg:grid-cols-4"
          >
            <div className="px-5 py-4">
              <span className="block text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                Outcome
              </span>
              <div className="mt-1.5 flex items-center gap-2 text-[18px] font-semibold text-ink-primary">
                {isSucceeded ? (
                  <CheckCircle2 className="h-5 w-5 text-status-success" aria-hidden="true" />
                ) : execution.status === "failed" ? (
                  <XCircle className="h-5 w-5 text-status-error" aria-hidden="true" />
                ) : (
                  <AlertTriangle className="h-5 w-5 text-status-warning" aria-hidden="true" />
                )}
                <span>
                  {isSucceeded
                    ? "Completed"
                    : execution.status === "failed"
                      ? "Failed"
                      : "Needs Review"}
                </span>
              </div>
            </div>

            <div className="px-5 py-4">
              <span className="block text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                Steps Completed
              </span>
              <span className="mt-1.5 block text-[20px] font-semibold tabular-nums text-ink-primary">
                {execution.completed_step_count} / {execution.total_steps}
              </span>
            </div>

            <div className="px-5 py-4">
              <span className="block text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                Run Duration
              </span>
              <span className="mt-1.5 block text-[20px] font-semibold tabular-nums text-ink-primary">
                {formatDurationMs(execution.duration_ms)}
              </span>
            </div>

            <div className="px-5 py-4">
              {Object.keys(execution.sanitized_inputs).length > 0 ? (
                <>
                  <span className="block text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                    Inputs Used
                  </span>
                  <span className="mt-1.5 block truncate text-[16px] font-semibold text-ink-primary">
                    {Object.entries(execution.sanitized_inputs)
                      .map(([k, v]) => `${k.replaceAll("_", " ")}: ${String(v)}`)
                      .join(" · ")}
                  </span>
                </>
              ) : (
                <>
                  <span className="block text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                    Collected Items
                  </span>
                  <span className="mt-1.5 block text-[20px] font-semibold tabular-nums text-ink-primary">
                    {execution.extracted_outputs.length}
                  </span>
                </>
              )}
            </div>
          </section>

          {report || reportLoading || reportError ? (
            <ReportView
              report={report}
              loading={reportLoading}
              generating={reportGenerating}
              error={reportError}
              onGenerateAiReport={(regen) => void handleGenerateAiReport(regen)}
            />
          ) : execution.summary ? (
            <section
              aria-label="Deterministic execution summary"
              className="rounded-panel border border-border bg-surface p-5 text-[14px]"
            >
              <p className="font-semibold text-ink-primary">Execution Summary</p>
              <p className="mt-1 text-ink-secondary">{execution.summary.summary_text}</p>
            </section>
          ) : null}

          <section aria-label="Collected information" className="space-y-3">
            <h2 className="text-[18px] font-semibold text-ink-primary">
              Collected Information ({execution.extracted_outputs.length})
            </h2>
            {execution.extracted_outputs.length === 0 ? (
              <div className="rounded-panel border border-dashed border-border bg-surface p-5 text-[13px] text-ink-secondary">
                No structured outputs were extracted during this execution.
              </div>
            ) : (
              execution.extracted_outputs.map((out) => (
                <ResultRenderer key={out.output_id} output={out} />
              ))
            )}
          </section>

          <ComparisonResultPanel comparison={comparison} />

          <RecoverySummaryPanel
            attempts={recoveryAttempts}
            summaryText={report?.recovery_summary}
          />
        </TabsContent>

        <TabsContent value="canvas">
          <AgentExecutionCanvas
            title="Playwright Execution & Reporting Pipeline"
            pipelineMode="execution"
            nodeSpecs={EXECUTION_PIPELINE_NODES}
            events={events}
            defaultViewMode="simplified"
          />
        </TabsContent>

        <TabsContent value="steps">
          <div className="divide-y divide-border overflow-hidden rounded-panel border border-border bg-surface">
            {execution.step_results.map((sr) => (
              <div key={sr.step_id} className="space-y-1 px-4 py-3 text-[13px]">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    {sr.status === "succeeded" ? (
                      <CheckCircle2 className="h-4 w-4 text-status-success" aria-hidden="true" />
                    ) : (
                      <XCircle className="h-4 w-4 text-status-error" aria-hidden="true" />
                    )}
                    <span className="font-medium text-ink-primary">
                      {sr.step_name || sr.step_id}
                    </span>
                    {sr.action_type ? (
                      <Badge variant="secondary">{sr.action_type}</Badge>
                    ) : null}
                    {sr.recovery_tier_used ? (
                      <Badge variant="info">Recovered (Tier {sr.recovery_tier_used})</Badge>
                    ) : null}
                  </div>
                  <span className="font-mono text-[12px] tabular-nums text-ink-muted">
                    {formatDurationMs(sr.duration_ms)} · attempts: {sr.attempts}
                  </span>
                </div>
                {sr.selector_used ? (
                  <p className="font-mono text-[11px] text-ink-muted">
                    selector: {sr.selector_used}
                  </p>
                ) : null}
                {sr.error_message ? (
                  <p className="text-[12px] text-status-error">{sr.error_message}</p>
                ) : null}
              </div>
            ))}
          </div>
        </TabsContent>

        <TabsContent value="json">
          <JsonPreview data={execution} filename={`${execution.execution_id}.json`} />
        </TabsContent>
      </Tabs>
    </div>
  );
}
