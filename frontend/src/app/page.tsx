"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, ExternalLink, FileVideo2 } from "lucide-react";
import { WorkspaceSummary } from "@/components/dashboard/workspace-summary";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { StatusIndicator } from "@/components/shared/status-indicator";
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
import { workflowsService } from "@/services/workflows-service";
import type { ExecutionSummaryItem } from "@/types/execution";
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
  }, []);

  const recentRecordings = recordings.slice(0, 5);
  const recentWorkflows = workflows.slice(0, 3);
  const recentExecutions = executions.slice(0, 3);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Overview"
        description="Inspect captured browser demonstrations, verify schema compliance, and manage local recordings."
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
            <Button asChild>
              <Link href="/recordings">
                <span>All Recordings</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </Button>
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

      <section aria-label="Recent recordings" className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-[16px] font-semibold tracking-[-0.01em] text-ink-primary">
            Recent Recordings
          </h2>
          {recentWorkflows.length > 0 || recentExecutions.length > 0 ? (
        <div className="grid gap-6 lg:grid-cols-2">
          <section className="space-y-3" aria-label="Recent workflows">
            <div className="flex items-center justify-between">
              <h2 className="text-[16px] font-semibold tracking-[-0.01em] text-ink-primary">
                Recent Workflows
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
                <p className="p-4 text-[13px] text-ink-muted">No workflows generated yet.</p>
              ) : (
                recentWorkflows.map((wf) => (
                  <Link
                    key={wf.id}
                    href={`/workflows/${encodeURIComponent(wf.id)}`}
                    className="flex items-center justify-between gap-3 px-4 py-3 transition-surface hover:bg-hover"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-[13px] font-medium text-ink-primary">
                        {wf.name}
                      </p>
                      <p className="font-mono text-[11px] text-ink-muted">
                        {wf.step_count} steps · {wf.input_count} inputs
                      </p>
                    </div>
                    <Badge variant={wf.status === "approved" ? "success" : "warning"}>
                      {wf.status}
                    </Badge>
                  </Link>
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
                    className="flex items-center justify-between gap-3 px-4 py-3 transition-surface hover:bg-hover"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-[13px] font-medium text-ink-primary">
                        {ex.workflow_name}
                      </p>
                      <p className="font-mono text-[11px] tabular-nums text-ink-muted">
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
            description="Load the Echo Chrome extension from extension/dist, open the local demonstration catalog, and submit your first sanitized recording."
            action={
              <div className="flex flex-wrap items-center justify-center gap-2">
                <Button variant="outline" size="sm" asChild>
                  <Link href="/settings">Extension Setup</Link>
                </Button>
                <Button size="sm" asChild>
                  <a
                    href={FRONTEND_CONFIG.demoCatalogUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    Open Demo Catalog
                  </a>
                </Button>
              </div>
            }
          />
        ) : (
          <div className="overflow-hidden rounded-panel border border-border bg-surface">
            <Table>
              <TableHeader>
                <TableRow className="hover:bg-transparent">
                  <TableHead>Recording</TableHead>
                  <TableHead>Website</TableHead>
                  <TableHead>Events</TableHead>
                  <TableHead>Duration</TableHead>
                  <TableHead>Created</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="text-right">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {recentRecordings.map((rec) => (
                  <TableRow key={rec.id}>
                    <TableCell>
                      <Link
                        href={`/recordings/${encodeURIComponent(rec.id)}`}
                        className="block font-medium text-ink-primary transition-surface hover:text-accent-text"
                      >
                        {rec.name}
                      </Link>
                      <span className="font-mono text-[11px] text-ink-muted">
                        {rec.id}
                      </span>
                    </TableCell>
                    <TableCell className="font-mono text-[12px] text-ink-secondary">
                      {rec.authorized_origin}
                    </TableCell>
                    <TableCell className="font-mono text-[12px] tabular-nums text-ink-primary">
                      {rec.event_count}
                    </TableCell>
                    <TableCell className="font-mono text-[12px] tabular-nums text-ink-secondary">
                      {formatDurationMs(rec.duration_ms)}
                    </TableCell>
                    <TableCell className="text-[12px] tabular-nums text-ink-secondary">
                      {formatTimestamp(rec.created_at)}
                    </TableCell>
                    <TableCell>
                      <StatusIndicator status={rec.status} />
                    </TableCell>
                    <TableCell className="text-right">
                      <Link
                        href={`/recordings/${encodeURIComponent(rec.id)}`}
                        className="inline-flex items-center gap-1 text-[12px] font-medium text-accent-text hover:underline"
                      >
                        <span>Inspect</span>
                        <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                      </Link>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        )}
      </section>

      {recentWorkflows.length > 0 || recentExecutions.length > 0 ? (
        <div className="grid gap-6 lg:grid-cols-2">
          <section className="space-y-3" aria-label="Recent workflows">
            <div className="flex items-center justify-between">
              <h2 className="text-[16px] font-semibold tracking-[-0.01em] text-ink-primary">
                Recent Workflows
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
                <p className="p-4 text-[13px] text-ink-muted">No workflows generated yet.</p>
              ) : (
                recentWorkflows.map((wf) => (
                  <Link
                    key={wf.id}
                    href={`/workflows/${encodeURIComponent(wf.id)}`}
                    className="flex items-center justify-between gap-3 px-4 py-3 transition-surface hover:bg-hover"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-[13px] font-medium text-ink-primary">
                        {wf.name}
                      </p>
                      <p className="font-mono text-[11px] text-ink-muted">
                        {wf.step_count} steps · {wf.input_count} inputs
                      </p>
                    </div>
                    <Badge variant={wf.status === "approved" ? "success" : "warning"}>
                      {wf.status}
                    </Badge>
                  </Link>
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
                    className="flex items-center justify-between gap-3 px-4 py-3 transition-surface hover:bg-hover"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-[13px] font-medium text-ink-primary">
                        {ex.workflow_name}
                      </p>
                      <p className="font-mono text-[11px] tabular-nums text-ink-muted">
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

      {total > 0 ? (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-panel border border-border bg-surface px-4 py-3 text-[12px] text-ink-secondary">
          <span>
            Capture new demonstrations on{" "}
            <code className="rounded bg-elevated px-1.5 py-0.5 font-mono text-ink-primary">
              {FRONTEND_CONFIG.demoCatalogUrl}
            </code>{" "}
            using the Echo Recorder extension.
          </span>
          <Link
            href="/settings"
            className="font-medium text-accent-text hover:underline"
          >
            View extension &amp; privacy settings
          </Link>
        </div>
      ) : null}
    </div>
  );
}
