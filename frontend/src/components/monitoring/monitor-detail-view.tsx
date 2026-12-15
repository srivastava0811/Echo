"use client";

import { useCallback, useRef, useState } from "react";
import { useRefreshLoop } from "@/hooks/use-refresh-loop";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Clock,
  ExternalLink,
  Pause,
  Pencil,
  Play,
  RefreshCw,
  Trash2,
  XCircle,
} from "lucide-react";
import { MonitorConfigDialog } from "@/components/monitoring/monitor-config-dialog";
import { MonitorStatusBadge } from "@/components/monitoring/monitor-status";
import { ReportView } from "@/components/reports/report-view";
import { ComparisonResultPanel } from "@/components/results/comparison-result";
import { ErrorState } from "@/components/shared/error-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";
import { executionsService } from "@/services/executions-service";
import { monitorsService } from "@/services/monitors-service";
import { workflowsService } from "@/services/workflows-service";
import type { ExecutionSummaryItem } from "@/types/execution";
import type { MonitorRecord } from "@/types/phase4";
import type { ExecutionReport, SnapshotComparisonResult } from "@/types/phase3";
import type { WorkflowRecord } from "@/types/workflow";
import { formatDurationMs, formatTimestamp } from "@/utils/format";

export function MonitorDetailView({ monitorId }: { monitorId: string }) {
  const router = useRouter();
  const { notify } = useToast();
  const [monitor, setMonitor] = useState<MonitorRecord | null>(null);
  const [workflow, setWorkflow] = useState<WorkflowRecord | null>(null);
  const [history, setHistory] = useState<ExecutionSummaryItem[]>([]);
  const [latestReport, setLatestReport] = useState<ExecutionReport | null>(null);
  const [latestComparison, setLatestComparison] = useState<SnapshotComparisonResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [editOpen, setEditOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [refreshError, setRefreshError] = useState<string | null>(null);
  const artifactCache = useRef<{ executionId: string | null; report: ExecutionReport | null; comparison: SnapshotComparisonResult | null }>({ executionId: null, report: null, comparison: null });

  const loadData = useCallback(async (isCurrent: () => boolean, background: boolean) => {
    if (!background) setLoading(true);
    try {
      const [mon, hist] = await Promise.all([
        monitorsService.getById(monitorId),
        monitorsService.history(monitorId),
      ]);

      const wf = await workflowsService.getById(mon.workflow_id).catch(() => null);
      const sameExecution = artifactCache.current.executionId === mon.last_execution_id;
      let report: ExecutionReport | null = sameExecution ? artifactCache.current.report : null;
      let comparison: SnapshotComparisonResult | null = sameExecution ? artifactCache.current.comparison : null;
      if (mon.last_execution_id) {
        const [rptRes, cmpRes] = await Promise.allSettled([
          executionsService.getExistingReport(mon.last_execution_id),
          executionsService.getComparison(mon.last_execution_id),
        ]);
        if (rptRes.status === "fulfilled") report = rptRes.value;
        if (cmpRes.status === "fulfilled") comparison = cmpRes.value;
      }
      if (!isCurrent()) return;
      artifactCache.current = { executionId: mon.last_execution_id ?? null, report, comparison };
      setMonitor(mon);
      setHistory(hist.items);
      setWorkflow(wf);
      setLatestReport(report);
      setLatestComparison(comparison);
      setError(null);
      setRefreshError(null);
    } catch (err) {
      if (!isCurrent()) return;
      const message = err instanceof Error ? err.message : "Unable to load monitor.";
      if (background) setRefreshError(message);
      else setError(message);
    } finally {
      if (isCurrent()) setLoading(false);
    }
  }, [monitorId]);

  const refresh = useRefreshLoop(loadData, editOpen || busy);

  async function handlePauseResume() {
    if (!monitor) return;
    setBusy(true);
    try {
      const updated =
        monitor.lifecycle_status === "active"
          ? await monitorsService.pause(monitor.id)
          : await monitorsService.resume(monitor.id);
      setMonitor(updated);
      notify({
        title: updated.lifecycle_status === "active" ? "Monitor resumed" : "Monitor paused",
        tone: "info",
      });
    } catch (err) {
      notify({
        title: err instanceof Error ? err.message : "Could not change monitor state",
        tone: "error",
      });
    } finally {
      setBusy(false);
    }
  }

  async function handleRunNow() {
    if (!monitor) return;
    try {
      const exec = await monitorsService.runNow(monitor.id);
      notify({ title: "Monitor run dispatched", tone: "success" });
      router.push(`/executions/${encodeURIComponent(exec.execution_id)}`);
    } catch (err) {
      notify({
        title: err instanceof Error ? err.message : "Could not start execution",
        tone: "error",
      });
    }
  }

  async function handleDelete() {
    if (!monitor) return;
    await monitorsService.remove(monitor.id);
    notify({ title: "Monitor deleted", tone: "info" });
    router.push("/monitoring");
  }

  if (loading) {
    return <Skeleton className="h-64 w-full" />;
  }
  if (error || !monitor) {
    return (
      <ErrorState
        title="Monitor unavailable"
        message={error || "Monitor not found."}
        onRetry={() => void refresh()}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <Link
          href="/monitoring"
          className="inline-flex items-center gap-1.5 text-[13px] font-medium text-ink-secondary hover:text-ink-primary"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Back to Monitoring</span>
        </Link>
      </div>

      <header className="flex flex-wrap items-start justify-between gap-4 border-b border-border pb-5">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-[28px] font-semibold tracking-[-0.02em] text-ink-primary">
              {monitor.name}
            </h1>
            <MonitorStatusBadge
              lifecycle={monitor.lifecycle_status}
              activity={monitor.activity_status}
            />
          </div>
          <p className="text-[13.5px] text-ink-secondary">
            Workflow:{" "}
            <Link
              href={`/workflows/${encodeURIComponent(monitor.workflow_id)}`}
              className="font-medium text-accent-text hover:underline"
            >
              {monitor.workflow_name} (v{monitor.approved_workflow_version})
            </Link>{" "}
            · {monitor.schedule_summary}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" onClick={() => void handleRunNow()}>
            <Play className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Run now</span>
          </Button>
          <Button size="sm" variant="outline" onClick={() => void handlePauseResume()}>
            {monitor.lifecycle_status === "active" ? (
              <>
                <Pause className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Pause</span>
              </>
            ) : (
              <>
                <Play className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Resume</span>
              </>
            )}
          </Button>
          <Button size="sm" variant="outline" onClick={() => setEditOpen(true)}>
            <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Configure</span>
          </Button>
          <Button size="sm" variant="ghost" aria-label="Refresh monitor" onClick={() => void refresh()}>
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          </Button>
          <Button size="sm" variant="ghost" onClick={() => void handleDelete()}>
            <Trash2 className="h-3.5 w-3.5 text-status-error" aria-hidden="true" />
          </Button>
        </div>
      </header>

      <p role="status" className="text-[12px] text-ink-muted">{refreshError ? `Updates interrupted: ${refreshError} Showing the last loaded data; retrying automatically.` : "Updates automatically every 5 seconds while this page is visible."}</p>

      {monitor.attention_reason ? (
        <div className="flex items-start gap-2.5 rounded-panel border border-[var(--status-warning-border)] bg-[var(--status-warning-bg)] p-4 text-[13.5px]">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-status-warning" aria-hidden="true" />
          <div className="space-y-1">
            <p className="font-semibold text-ink-primary">Attention Required</p>
            <p className="text-ink-secondary">{monitor.attention_reason}</p>
          </div>
        </div>
      ) : null}

      {/* Schedule & Limits Summary */}
      <div className="grid divide-y divide-border overflow-hidden rounded-panel border border-border bg-surface sm:grid-cols-2 sm:divide-x sm:divide-y-0 lg:grid-cols-4">
        <div className="px-4 py-3.5">
          <span className="block text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
            Schedule &amp; Time Zone
          </span>
          <span className="mt-1 block text-[13.5px] font-medium text-ink-primary">
            {monitor.schedule_summary}
          </span>
        </div>
        <div className="px-4 py-3.5">
          <span className="block text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
            Last Run
          </span>
          <span className="mt-1 block text-[13.5px] text-ink-primary tabular-nums">
            {monitor.last_execution_at ? formatTimestamp(monitor.last_execution_at) : "Never"}
          </span>
        </div>
        <div className="px-4 py-3.5">
          <span className="block text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
            Next Run
          </span>
          <span className="mt-1 block text-[13.5px] text-ink-primary tabular-nums">
            {monitor.next_run_at ? formatTimestamp(monitor.next_run_at) : "Paused / None"}
          </span>
        </div>
        <div className="px-4 py-3.5">
          <span className="block text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
            Runs / Discoveries
          </span>
          <span className="mt-1 block text-[15px] font-semibold text-ink-primary tabular-nums">
            {monitor.total_runs} runs · {monitor.total_discoveries} discoveries
          </span>
        </div>
      </div>

      {/* Latest Report & Historical Comparison */}
      {latestReport ? (
        <section className="space-y-3" data-testid="latest-monitor-findings" data-execution-id={latestReport.execution_id}>
          <h2 className="text-[16px] font-semibold text-ink-primary">Latest Findings</h2>
          <ReportView
            report={latestReport}
            loading={false}
            generating={false}
            error={null}
            onGenerateAiReport={() => undefined}
          />
        </section>
      ) : null}

      {latestComparison ? <ComparisonResultPanel comparison={latestComparison} /> : null}

      {/* Execution History */}
      <section className="space-y-3">
        <h2 className="text-[16px] font-semibold text-ink-primary">
          Execution History ({history.length})
        </h2>
        {history.length === 0 ? (
          <div className="rounded-panel border border-dashed border-border bg-surface p-6 text-[13px] text-ink-secondary">
            No executions recorded for this monitor yet. Click &quot;Run now&quot; or wait for the next scheduled check.
          </div>
        ) : (
          <div className="divide-y divide-border overflow-hidden rounded-panel border border-border bg-surface">
            {history.map((item) => (
              <div
                key={item.execution_id}
                className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-[13px]"
              >
                <div className="flex items-center gap-2.5">
                  {item.status === "running" || item.status === "queued" || item.status === "awaiting_approval" ? (
                    <Clock className="h-4 w-4 text-ink-muted" aria-hidden="true" />
                  ) : item.status === "completed" || item.status === "succeeded" ? (
                    <CheckCircle2 className="h-4 w-4 text-status-success" aria-hidden="true" />
                  ) : (
                    <XCircle className="h-4 w-4 text-status-error" aria-hidden="true" />
                  )}
                  <span className="font-medium text-ink-primary tabular-nums">
                    {formatTimestamp(item.started_at)}
                  </span>
                  <Badge variant="secondary">
                    {item.trigger_type === "manual" ? "Run now" : "Scheduled"}
                  </Badge>
                  <Badge variant="secondary">{item.status}</Badge>
                </div>

                <div className="flex items-center gap-3 text-[12px] text-ink-muted tabular-nums">
                  <span>{formatDurationMs(item.duration_ms)}</span>
                  <Link
                    href={`/executions/${encodeURIComponent(item.execution_id)}`}
                    className="inline-flex items-center gap-1 font-medium text-accent-text hover:underline"
                  >
                    <span>View report</span>
                    <ExternalLink className="h-3 w-3" aria-hidden="true" />
                  </Link>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Configuration Summary */}
      <section className="space-y-3 rounded-panel border border-border bg-surface p-5 text-[13px]">
        <h2 className="text-[15px] font-semibold text-ink-primary">Monitor Configuration</h2>
        <div className="grid gap-4 sm:grid-cols-4">
          <div>
            <p className="text-[11.5px] font-medium uppercase tracking-wide text-ink-muted">
              Browser Mode
            </p>
            <p className="mt-1 text-ink-primary">
              {monitor.execution_policy.execution_mode === "headless"
                ? "Run in background"
                : "Watch browser"}
            </p>
          </div>
          <div>
            <p className="text-[11.5px] font-medium uppercase tracking-wide text-ink-muted">
              Persistent Inputs
            </p>
            <p className="mt-1 break-all font-mono text-ink-primary">
              {Object.keys(monitor.persistent_inputs).length > 0
                ? JSON.stringify(monitor.persistent_inputs)
                : "None"}
            </p>
          </div>
          <div>
            <p className="text-[11.5px] font-medium uppercase tracking-wide text-ink-muted">
              Reporting Policy
            </p>
            <p className="mt-1 text-ink-primary">
              {monitor.reporting_policy.replaceAll("_", " ")}
            </p>
          </div>
          <div>
            <p className="text-[11.5px] font-medium uppercase tracking-wide text-ink-muted">
              Conditions &amp; Limits
            </p>
            <p className="mt-1 text-ink-primary">
              {monitor.conditions.length} rule(s) · auto-pause after{" "}
              {monitor.execution_policy.max_consecutive_failures} failures
            </p>
          </div>
        </div>
      </section>

      <MonitorConfigDialog
        open={editOpen}
        workflow={workflow}
        existingMonitor={monitor}
        onClose={() => setEditOpen(false)}
        onSaved={() => void refresh()}
      />
    </div>
  );
}
