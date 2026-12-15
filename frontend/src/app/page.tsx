"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  Clock,
  ExternalLink,
  FileVideo2,
  GitBranch,
  Play,
} from "lucide-react";
import { WorkspaceSummary } from "@/components/dashboard/workspace-summary";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { StatusIndicator } from "@/components/shared/status-indicator";
import { NewAutomationDialog } from "@/components/studio/new-automation-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useHealth } from "@/hooks/use-health";
import { useRecordings } from "@/hooks/use-recordings";
import { FRONTEND_CONFIG } from "@/lib/config";
import { executionsService } from "@/services/executions-service";
import { monitorsService } from "@/services/monitors-service";
import { workflowsService } from "@/services/workflows-service";
import type { ExecutionSummaryItem } from "@/types/execution";
import type { MonitorRecord } from "@/types/phase4";
import type { WorkflowSummary } from "@/types/workflow";
import { formatDurationMs, formatTimestamp } from "@/utils/format";

export default function OverviewPage() {
  const { health, loading: healthLoading } = useHealth(30000);
  const {
    recordings,
    total,
    loading: recLoading,
    error: recError,
    refresh,
  } = useRecordings();
  const [workflows, setWorkflows] = useState<WorkflowSummary[]>([]);
  const [workflowsLoading, setWorkflowsLoading] = useState(true);
  const [executions, setExecutions] = useState<ExecutionSummaryItem[]>([]);
  const [executionsLoading, setExecutionsLoading] = useState(true);
  const [monitors, setMonitors] = useState<MonitorRecord[]>([]);

  useEffect(() => {
    void workflowsService
      .list()
      .then((res) => setWorkflows(res.items))
      .catch(() => setWorkflows([]))
      .finally(() => setWorkflowsLoading(false));

    void executionsService
      .list()
      .then((res) => setExecutions(res.items))
      .catch(() => setExecutions([]))
      .finally(() => setExecutionsLoading(false));

    void monitorsService
      .list()
      .then((res) => setMonitors(res.items))
      .catch(() => setMonitors([]));
  }, []);

  const recentRecordings = recordings.slice(0, 5);
  const recentWorkflows = workflows.slice(0, 4);
  const recentExecutions = executions.slice(0, 4);
  const pendingDrafts = workflows.filter((wf) => wf.status === "draft");
  const failedExecutions = executions.filter((ex) => ex.status === "failed");

  return (
    <div className="space-y-6">
      <PageHeader
        title="Overview"
        description="Teach Echo browser tasks once, review generated automations, and run them reliably."
        actions={
          <>
            <Button variant="outline" size="default" asChild>
              <a
                href={FRONTEND_CONFIG.demoCatalogUrl}
                target="_blank"
                rel="noopener noreferrer"
              >
                <span>Demo Catalog</span>
                <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
              </a>
            </Button>
            <NewAutomationDialog />
          </>
        }
      />

      <WorkspaceSummary
        recordings={recordings}
        total={total}
        recordingsLoading={recLoading}
        workflows={workflows}
        workflowsLoading={workflowsLoading}
        executions={executions}
        executionsLoading={executionsLoading}
        health={health}
        healthLoading={healthLoading}
      />

      {monitors.length > 0 ? (
        <section
          aria-label="Autonomous monitoring status"
          className="flex flex-wrap items-center justify-between gap-4 rounded-panel border border-border bg-surface px-5 py-3.5 text-[13px]"
        >
          <div className="flex flex-wrap items-center gap-3">
            <Clock className="h-4 w-4 text-accent-text" aria-hidden="true" />
            <span className="font-semibold text-ink-primary">
              {monitors.filter((m) => m.enabled && m.lifecycle_status === "active").length} Active Monitor(s)
            </span>
            <span className="text-ink-secondary">
              {monitors.reduce((sum, m) => sum + m.total_discoveries, 0)} discovery alert(s)
              {monitors.some(
                (m) =>
                  m.lifecycle_status === "requires_attention" ||
                  m.lifecycle_status === "requires_review"
              )
                ? " · Attention required"
                : ""}
            </span>
          </div>
          <Button variant="outline" size="sm" asChild>
            <Link href="/monitoring">Open Monitoring</Link>
          </Button>
        </section>
      ) : null}

      {!workflowsLoading && workflows.length === 0 ? (
        <section
          aria-label="Getting started with Echo"
          className="rounded-panel border border-border bg-surface p-5"
        >
          <p className="text-[14px] font-semibold text-ink-primary">
            How Echo Studio works
          </p>
          <div className="mt-3 grid gap-3 md:grid-cols-3">
            <div className="rounded-button border border-border bg-app p-3.5">
              <p className="text-[12px] font-semibold text-accent-text">
                1. Record a task
              </p>
              <p className="mt-1 text-[12px] text-ink-secondary">
                Perform any task once on an authorized website using the Echo Recorder extension.
              </p>
            </div>
            <div className="rounded-button border border-border bg-app p-3.5">
              <p className="text-[12px] font-semibold text-accent-text">
                2. Let Echo build an automation
              </p>
              <p className="mt-1 text-[12px] text-ink-secondary">
                Echo interprets your goal, detects configurable inputs, and creates structured browser steps.
              </p>
            </div>
            <div className="rounded-button border border-border bg-app p-3.5">
              <p className="text-[12px] font-semibold text-accent-text">
                3. Review and run it
              </p>
              <p className="mt-1 text-[12px] text-ink-secondary">
                Verify actions, approve permissions, customize inputs, and watch Playwright execute live.
              </p>
            </div>
          </div>
        </section>
      ) : null}

      {pendingDrafts.length > 0 || failedExecutions.length > 0 ? (
        <div className="grid gap-3 md:grid-cols-2">
          {pendingDrafts.length > 0 ? (
            <div className="flex items-center justify-between gap-3 rounded-panel border border-[var(--status-warning-border)] bg-[var(--status-warning-bg)] px-4 py-3 text-[13px]">
              <div className="min-w-0">
                <p className="font-semibold text-ink-primary">
                  {pendingDrafts.length} automation draft
                  {pendingDrafts.length === 1 ? "" : "s"} awaiting review
                </p>
                <p className="truncate text-[12px] text-ink-secondary">
                  Next: {pendingDrafts[0].name}
                </p>
              </div>
              <Button variant="outline" size="sm" asChild>
                <Link href={`/workflows/${encodeURIComponent(pendingDrafts[0].id)}`}>
                  <span>Review</span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </Button>
            </div>
          ) : null}

          {failedExecutions.length > 0 ? (
            <div className="flex items-center justify-between gap-3 rounded-panel border border-[var(--status-error-border)] bg-[var(--status-error-bg)] px-4 py-3 text-[13px]">
              <div className="flex min-w-0 items-center gap-2.5">
                <AlertCircle className="h-4 w-4 shrink-0 text-status-error" aria-hidden="true" />
                <div className="min-w-0">
                  <p className="font-semibold text-ink-primary">
                    {failedExecutions.length} recent execution failure
                    {failedExecutions.length === 1 ? "" : "s"}
                  </p>
                  <p className="truncate text-[12px] text-ink-secondary">
                    Latest: {failedExecutions[0].workflow_name}
                  </p>
                </div>
              </div>
              <Button variant="outline" size="sm" asChild>
                <Link
                  href={`/executions/${encodeURIComponent(failedExecutions[0].execution_id)}`}
                >
                  <span>Inspect</span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </Button>
            </div>
          ) : null}
        </div>
      ) : null}

      {recentWorkflows.length > 0 || recentExecutions.length > 0 ? (
        <div className="grid gap-6 lg:grid-cols-2">
          <section className="space-y-3" aria-label="Recent workflows">
            <div className="flex items-center justify-between">
              <h2 className="text-[16px] font-semibold tracking-[-0.01em] text-ink-primary">
                Recent Automations
              </h2>
              <Link
                href="/workflows"
                className="text-[13px] font-medium text-accent-text hover:underline"
              >
                View all ({workflows.length})
              </Link>
            </div>
            <div className="divide-y divide-border overflow-hidden rounded-panel border border-border bg-surface">
              {recentWorkflows.length === 0 ? (
                <p className="p-4 text-[13px] text-ink-muted">No automations built yet.</p>
              ) : (
                recentWorkflows.map((wf) => (
                  <div
                    key={wf.id}
                    className="flex items-center justify-between gap-3 px-4 py-3 transition-surface hover:bg-hover/60"
                  >
                    <Link
                      href={`/workflows/${encodeURIComponent(wf.id)}`}
                      className="min-w-0 flex-1"
                    >
                      <p className="truncate text-[13.5px] font-medium text-ink-primary">
                        {wf.name}
                      </p>
                      <p className="text-[12px] text-ink-secondary">
                        {wf.step_count} actions · {wf.input_count}{" "}
                        {wf.input_count === 1 ? "input" : "inputs"}
                      </p>
                    </Link>
                    <div className="flex shrink-0 items-center gap-2">
                      <Badge variant={wf.status === "approved" ? "success" : "warning"}>
                        {wf.status}
                      </Badge>
                      <Button variant="ghost" size="sm" asChild>
                        <Link href={`/workflows/${encodeURIComponent(wf.id)}`}>
                          {wf.status === "approved" ? (
                            <>
                              <Play className="h-3 w-3" aria-hidden="true" />
                              <span>Run</span>
                            </>
                          ) : (
                            <span>Review</span>
                          )}
                        </Link>
                      </Button>
                    </div>
                  </div>
                ))
              )}
            </div>
          </section>

          <section className="space-y-3" aria-label="Recent executions">
            <div className="flex items-center justify-between">
              <h2 className="text-[16px] font-semibold tracking-[-0.01em] text-ink-primary">
                Recent Executions
              </h2>
              <Link
                href="/executions"
                className="text-[13px] font-medium text-accent-text hover:underline"
              >
                View all ({executions.length})
              </Link>
            </div>
            <div className="divide-y divide-border overflow-hidden rounded-panel border border-border bg-surface">
              {recentExecutions.length === 0 ? (
                <p className="p-4 text-[13px] text-ink-muted">No executions run yet.</p>
              ) : (
                recentExecutions.map((ex) => (
                  <Link
                    key={ex.execution_id}
                    href={`/executions/${encodeURIComponent(ex.execution_id)}`}
                    className="flex items-center justify-between gap-3 px-4 py-3 transition-surface hover:bg-hover/60"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-[13.5px] font-medium text-ink-primary">
                        {ex.workflow_name}
                      </p>
                      <p className="text-[12px] tabular-nums text-ink-secondary">
                        {ex.completed_step_count}/{ex.total_steps} steps ·{" "}
                        {formatDurationMs(ex.duration_ms)}
                      </p>
                    </div>
                    <Badge
                      variant={
                        ex.status === "completed" || ex.status === "succeeded"
                          ? "success"
                          : ex.status === "failed"
                            ? "destructive"
                            : "warning"
                      }
                    >
                      {ex.status}
                    </Badge>
                  </Link>
                ))
              )}
            </div>
          </section>
        </div>
      ) : null}

      <section aria-label="Recent recordings" className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-[16px] font-semibold tracking-[-0.01em] text-ink-primary">
            Recent Recordings
          </h2>
          {total > 0 ? (
            <Link
              href="/recordings"
              className="text-[13px] font-medium text-accent-text transition-surface hover:underline"
            >
              View all ({total})
            </Link>
          ) : null}
        </div>

        {recLoading ? (
          <div className="space-y-2 rounded-panel border border-border bg-surface p-4">
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
          </div>
        ) : recError ? (
          <ErrorState
            title="Could not load recordings"
            message={recError}
            troubleshooting="Verify that the Echo FastAPI backend is running on 127.0.0.1:8000."
            onRetry={() => void refresh()}
          />
        ) : recentRecordings.length === 0 ? (
          <EmptyState
            icon={FileVideo2}
            title="No recordings captured yet"
            description="Open an authorized site with the Echo Chrome extension, record a task once, and submit it to build your first automation."
            action={
              <div className="flex flex-wrap items-center justify-center gap-2">
                <Button variant="outline" size="sm" asChild>
                  <Link href="/settings">Extension Setup</Link>
                </Button>
                <NewAutomationDialog size="sm" />
              </div>
            }
          />
        ) : (
          <div className="overflow-hidden rounded-panel border border-border bg-surface">
            <Table>
              <TableHeader>
                <TableRow className="hover:bg-transparent">
                  <TableHead>Demonstration</TableHead>
                  <TableHead>Website</TableHead>
                  <TableHead>Actions</TableHead>
                  <TableHead>Duration</TableHead>
                  <TableHead>Created</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="text-right">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {recentRecordings.map((rec) => {
                  let host = rec.authorized_origin;
                  try {
                    host = new URL(rec.authorized_origin).host;
                  } catch {
                    // keep origin
                  }
                  return (
                    <TableRow key={rec.id}>
                      <TableCell>
                        <Link
                          href={`/recordings/${encodeURIComponent(rec.id)}`}
                          className="block font-medium text-ink-primary transition-surface hover:text-accent-text"
                        >
                          {rec.name}
                        </Link>
                      </TableCell>
                      <TableCell className="text-[13px] text-ink-secondary">{host}</TableCell>
                      <TableCell className="text-[13px] tabular-nums text-ink-primary">
                        {rec.event_count}
                      </TableCell>
                      <TableCell className="text-[13px] tabular-nums text-ink-secondary">
                        {formatDurationMs(rec.duration_ms)}
                      </TableCell>
                      <TableCell className="text-[12px] tabular-nums text-ink-secondary">
                        {formatTimestamp(rec.created_at)}
                      </TableCell>
                      <TableCell>
                        <StatusIndicator status={rec.status} />
                      </TableCell>
                      <TableCell className="text-right">
                        <Button variant="outline" size="sm" asChild>
                          <Link href={`/recordings/${encodeURIComponent(rec.id)}?action=build`}>
                            <GitBranch className="h-3.5 w-3.5" aria-hidden="true" />
                            <span>Create Workflow</span>
                          </Link>
                        </Button>
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          </div>
        )}
      </section>
    </div>
  );
}
