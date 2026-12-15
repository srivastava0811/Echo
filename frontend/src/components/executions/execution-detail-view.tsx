"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock,
  RotateCcw,
  Square,
  XCircle,
} from "lucide-react";
import { AgentExecutionCanvas } from "@/components/canvas/agent-execution-canvas";
import { MonitorConfigDialog } from "@/components/monitoring/monitor-config-dialog";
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
import { workflowsService } from "@/services/workflows-service";
import {
  EXECUTION_PIPELINE_NODES,
  MONITORING_PIPELINE_NODES,
  type ExecutionEvent,
} from "@/types/events";
import type { ExecutionRecord } from "@/types/execution";
import type {
  ExecutionReport,
  PendingRecoveryApproval,
  RecoveryAttemptRecord,
  SnapshotComparisonResult,
} from "@/types/phase3";
import type { WorkflowRecord } from "@/types/workflow";
import { formatDurationMs, formatTimestamp } from "@/utils/format";

function formatSecondsLabel(ms: number): string {
  if (!Number.isFinite(ms) || ms <= 0) return "0.0 seconds";
  if (ms < 1000) return `${ms} ms`;
  return `${(ms / 1000).toFixed(1)} seconds`;
}

const UNDERLINE_TAB_CLASS =
  "rounded-none border-b-2 border-transparent bg-transparent px-0 pb-2.5 pt-1 text-[14px] font-medium text-ink-secondary shadow-none hover:text-ink-primary data-[state=active]:border-accent data-[state=active]:bg-transparent data-[state=active]:text-accent-text data-[state=active]:shadow-none";

export function ExecutionDetailView({ executionId }: { executionId: string }) {
  const router = useRouter();
  const { notify } = useToast();
  const [execution, setExecution] = useState<ExecutionRecord | null>(null);
  const [monitorWorkflow, setMonitorWorkflow] = useState<WorkflowRecord | null>(null);
  const [monitorDialogOpen, setMonitorDialogOpen] = useState(false);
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

  async function handleOpenEnableMonitoring() {
    if (!execution) return;
    try {
      const wf = monitorWorkflow ?? (await workflowsService.getById(execution.workflow_id));
      setMonitorWorkflow(wf);
      setMonitorDialogOpen(true);
    } catch (err) {
      notify({
        title: err instanceof Error ? err.message : "Could not load workflow for monitoring",
        tone: "error",
      });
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

  const sourcesCount = Math.max(
    execution.sources_checked.length,
    report?.source_references.length ?? 0
  );
  const findingsCount = report ? report.key_findings.length : execution.extracted_outputs.length;
  const changesCount = comparison?.compatible
    ? comparison.added.length + comparison.modified.length + comparison.removed.length
    : 0;
  const succeededRecoveries = recoveryAttempts.filter((a) => a.status === "succeeded").length;

  return (
    <div className="space-y-6">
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

      <header className="space-y-5">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
          <div className="space-y-1">
            <p className="text-[13.5px] font-medium text-ink-secondary">
              {execution.workflow_name}
            </p>
            <h1 className="text-[28px] font-semibold leading-tight tracking-[-0.025em] text-ink-primary sm:text-[32px]">
              Your execution report
            </h1>
          </div>

          <div className="flex shrink-0 items-center gap-2">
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
            {isSucceeded ? (
              <Button
                variant="outline"
                size="sm"
                onClick={() => void handleOpenEnableMonitoring()}
                data-testid="exec-enable-monitoring-btn"
              >
                <Clock className="h-3.5 w-3.5 text-accent-text" aria-hidden="true" />
                <span>Enable Monitoring</span>
              </Button>
            ) : null}
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 text-[13.5px]">
          <div className="flex items-center gap-2 font-medium">
            {isSucceeded ? (
              <>
                <CheckCircle2 className="h-4 w-4 text-status-success" aria-hidden="true" />
                <span className="text-status-success">Execution completed</span>
              </>
            ) : execution.status === "failed" ? (
              <>
                <XCircle className="h-4 w-4 text-status-error" aria-hidden="true" />
                <span className="text-status-error">Execution failed</span>
              </>
            ) : (
              <>
                <AlertTriangle className="h-4 w-4 text-status-warning" aria-hidden="true" />
                <span className="text-status-warning">
                  {isRunning ? "Execution running" : "Needs review"}
                </span>
              </>
            )}
          </div>

          <div className="flex items-center gap-3 text-ink-secondary">
            <span className="tabular-nums">{formatSecondsLabel(execution.duration_ms)}</span>
            <button
              type="button"
              onClick={() => setDetailsOpen((prev) => !prev)}
              className="inline-flex items-center gap-1 rounded-button px-1.5 py-0.5 text-[12px] text-ink-muted hover:bg-hover hover:text-ink-primary"
            >
              {detailsOpen ? (
                <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              <span>Details</span>
            </button>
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
              <span className="block text-[11px] text-ink-muted">Completed</span>
              <span className="font-mono tabular-nums text-ink-primary">
                {formatTimestamp(execution.completed_at || execution.started_at)}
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

        <section
          aria-label="At-a-glance run highlights"
          data-testid="execution-highlights-strip"
          className="grid grid-cols-3 gap-6 pt-2"
        >
          <div>
            <span className="block text-[32px] font-semibold leading-none tabular-nums tracking-[-0.02em] text-ink-primary">
              {sourcesCount}
            </span>
            <span className="mt-2 block text-[13px] text-ink-secondary">
              {sourcesCount === 1 ? "Source checked" : "Sources checked"}
            </span>
          </div>

          <div>
            <span className="block text-[32px] font-semibold leading-none tabular-nums tracking-[-0.02em] text-ink-primary">
              {findingsCount}
            </span>
            <span className="mt-2 block text-[13px] text-ink-secondary">
              {changesCount > 0
                ? findingsCount === 1
                  ? "New finding"
                  : "New findings"
                : findingsCount === 1
                  ? "Key finding"
                  : "Key findings"}
            </span>
          </div>

          <div>
            {recoveryAttempts.length > 0 ? (
              <>
                <span className="block text-[32px] font-semibold leading-none tabular-nums tracking-[-0.02em] text-ink-primary">
                  {succeededRecoveries}
                </span>
                <span className="mt-2 block text-[13px] text-ink-secondary">
                  {succeededRecoveries === 1 ? "Recovered action" : "Recovered actions"}
                </span>
              </>
            ) : (
              <>
                <span className="block text-[32px] font-semibold leading-none tabular-nums tracking-[-0.02em] text-ink-primary">
                  {execution.completed_step_count}/{execution.total_steps}
                </span>
                <span className="mt-2 block text-[13px] text-ink-secondary">
                  Steps completed
                </span>
              </>
            )}
          </div>
        </section>
      </header>

      <RecoveryProgress events={events} />

      <RecoveryReviewDialog
        pending={pendingRecovery}
        submitting={submittingDecision}
        onDecision={(d) => void handleRecoveryDecision(d)}
      />

      <Tabs defaultValue="report">
        <TabsList className="h-auto w-full justify-start gap-6 rounded-none border-0 border-b border-border bg-transparent p-0">
          <TabsTrigger value="report" className={UNDERLINE_TAB_CLASS}>
            Report
          </TabsTrigger>
          <TabsTrigger value="changes" className={UNDERLINE_TAB_CLASS}>
            Changes{changesCount > 0 ? ` (${changesCount})` : ""}
          </TabsTrigger>
          <TabsTrigger value="recovery" className={UNDERLINE_TAB_CLASS}>
            Recovery{recoveryAttempts.length > 0 ? ` (${recoveryAttempts.length})` : ""}
          </TabsTrigger>
          <TabsTrigger value="trace" className={UNDERLINE_TAB_CLASS}>
            Trace
          </TabsTrigger>
        </TabsList>

        <TabsContent value="report" className="space-y-6 pt-3">
          {report || reportLoading || reportError ? (
            <ReportView
              report={report}
              loading={reportLoading}
              generating={reportGenerating}
              error={reportError}
              hideTitle
              onGenerateAiReport={(regen) => void handleGenerateAiReport(regen)}
            />
          ) : execution.summary ? (
            <section
              aria-label="Deterministic execution summary"
              className="space-y-2 text-[15px]"
            >
              <p className="font-semibold text-ink-primary">Reporter summary</p>
              <p className="leading-7 text-ink-secondary">{execution.summary.summary_text}</p>
            </section>
          ) : null}

          {execution.extracted_outputs.length > 0 ? (
            <section aria-label="Collected information" className="space-y-3 border-t border-border pt-6">
              <h2 className="text-[15.5px] font-semibold text-ink-primary">
                Collected information ({execution.extracted_outputs.length})
              </h2>
              {execution.extracted_outputs.map((out) => (
                <ResultRenderer key={out.output_id} output={out} />
              ))}
            </section>
          ) : null}
        </TabsContent>

        <TabsContent value="changes" className="space-y-5 pt-3">
          {comparison ? (
            <ComparisonResultPanel comparison={comparison} />
          ) : (
            <div className="rounded-panel border border-border bg-surface p-5 text-[14px] text-ink-secondary">
              No historical comparison snapshot is available for this execution.
            </div>
          )}

          {report && report.detected_changes.length > 0 ? (
            <section className="space-y-2 rounded-panel border border-border bg-surface p-5">
              <h3 className="text-[15px] font-semibold text-ink-primary">
                Reported change highlights
              </h3>
              <ul className="list-disc space-y-1 pl-5 text-[14px] text-ink-secondary">
                {report.detected_changes.map((c, idx) => (
                  <li key={idx}>{c}</li>
                ))}
              </ul>
            </section>
          ) : null}
        </TabsContent>

        <TabsContent value="recovery" className="space-y-5 pt-3">
          {recoveryAttempts.length > 0 || report?.recovery_summary ? (
            <RecoverySummaryPanel
              attempts={recoveryAttempts}
              summaryText={report?.recovery_summary}
            />
          ) : (
            <div className="rounded-panel border border-border bg-surface p-5 text-[14px] text-ink-secondary">
              No recovery was needed — every step completed cleanly on the first attempt.
            </div>
          )}
        </TabsContent>

        <TabsContent value="trace" className="space-y-6 pt-3">
          <AgentExecutionCanvas
            title={
              execution.trigger_type !== "manual" ||
              execution.trigger_id?.startsWith("mon_")
                ? "Autonomous Monitoring & Reporting Pipeline"
                : "Playwright Execution & Reporting Pipeline"
            }
            pipelineMode={
              execution.trigger_type !== "manual" ||
              execution.trigger_id?.startsWith("mon_")
                ? "monitoring"
                : "execution"
            }
            nodeSpecs={
              execution.trigger_type !== "manual" ||
              execution.trigger_id?.startsWith("mon_")
                ? MONITORING_PIPELINE_NODES
                : EXECUTION_PIPELINE_NODES
            }
            events={events}
            defaultViewMode="simplified"
          />

          <section aria-label="Step results" className="space-y-2.5">
            <h3 className="text-[15px] font-semibold text-ink-primary">
              Step results ({execution.step_results.length})
            </h3>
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
          </section>

          <details className="rounded-panel border border-border bg-surface p-4">
            <summary className="cursor-pointer text-[13.5px] font-medium text-ink-secondary hover:text-ink-primary">
              Technical JSON
            </summary>
            <div className="mt-3">
              <JsonPreview data={execution} filename={`${execution.execution_id}.json`} />
            </div>
          </details>
        </TabsContent>
      </Tabs>

      <MonitorConfigDialog
        open={monitorDialogOpen}
        workflow={monitorWorkflow}
        defaultInputs={execution.sanitized_inputs}
        onClose={() => setMonitorDialogOpen(false)}
        onSaved={(mon) => router.push(`/monitoring/${encodeURIComponent(mon.id)}`)}
      />
    </div>
  );
}
