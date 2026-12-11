"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Activity, Eye, RefreshCw } from "lucide-react";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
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
import { executionsService } from "@/services/executions-service";
import type { ExecutionStatus, ExecutionSummaryItem } from "@/types/execution";
import { formatDurationMs, formatTimestamp } from "@/utils/format";

function executionBadgeVariant(
  status: ExecutionStatus
): "default" | "success" | "warning" | "destructive" | "info" | "secondary" {
  switch (status) {
    case "completed":
    case "succeeded":
      return "success";
    case "failed":
      return "destructive";
    case "cancelled":
    case "outcome_uncertain":
      return "warning";
    case "running":
    case "queued":
      return "info";
    default:
      return "secondary";
  }
}

export default function ExecutionsPage() {
  const [items, setItems] = useState<ExecutionSummaryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadExecutions = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await executionsService.list();
      setItems(res.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load executions.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadExecutions();
  }, [loadExecutions]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Executions"
        description="Inspect Playwright browser execution runs, step validation outcomes, extracted outputs, and snapshots."
        actions={
          <Button variant="outline" size="sm" onClick={() => void loadExecutions()}>
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Refresh</span>
          </Button>
        }
      />

      {loading ? (
        <div className="space-y-2 rounded-panel border border-border bg-surface p-4">
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-10 w-full" />
        </div>
      ) : error ? (
        <ErrorState
          title="Could not load executions"
          message={error}
          onRetry={() => void loadExecutions()}
        />
      ) : items.length === 0 ? (
        <EmptyState
          icon={Activity}
          title="No executions recorded yet"
          description="Approve a workflow and execute it via Playwright to view step timelines, extracted data, and snapshots."
          action={
            <Button size="sm" asChild>
              <Link href="/workflows">Open Workflows</Link>
            </Button>
          }
        />
      ) : (
        <div className="overflow-hidden rounded-panel border border-border bg-surface">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Workflow</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Mode / Trigger</TableHead>
                <TableHead>Steps</TableHead>
                <TableHead>Outputs</TableHead>
                <TableHead>Duration</TableHead>
                <TableHead>Started</TableHead>
                <TableHead className="text-right">Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {items.map((item) => (
                <TableRow key={item.execution_id}>
                  <TableCell>
                    <Link
                      href={`/executions/${encodeURIComponent(item.execution_id)}`}
                      className="font-medium text-ink-primary hover:text-accent-text hover:underline"
                    >
                      {item.workflow_name}
                    </Link>
                    <div className="font-mono text-[11px] text-ink-muted">
                      {item.execution_id} · v{item.workflow_version}
                    </div>
                  </TableCell>
                  <TableCell>
                    <Badge variant={executionBadgeVariant(item.status)}>{item.status}</Badge>
                  </TableCell>
                  <TableCell className="font-mono text-[12px] text-ink-secondary">
                    {item.execution_mode} · {item.trigger_type}
                  </TableCell>
                  <TableCell className="font-mono text-[12px] tabular-nums text-ink-secondary">
                    {item.completed_step_count}/{item.total_steps}
                  </TableCell>
                  <TableCell className="font-mono text-[12px] tabular-nums text-ink-secondary">
                    {item.output_count}
                    {item.snapshot_id ? " · snapshot" : ""}
                  </TableCell>
                  <TableCell className="font-mono text-[12px] tabular-nums text-ink-secondary">
                    {formatDurationMs(item.duration_ms)}
                  </TableCell>
                  <TableCell className="font-mono text-[12px] tabular-nums text-ink-muted">
                    {formatTimestamp(item.started_at)}
                  </TableCell>
                  <TableCell className="text-right">
                    <Button variant="ghost" size="sm" asChild>
                      <Link href={`/executions/${encodeURIComponent(item.execution_id)}`}>
                        <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>Inspect</span>
                      </Link>
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </div>
  );
}
