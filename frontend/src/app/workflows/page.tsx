"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Copy, Eye, GitBranch, RefreshCw, Trash2 } from "lucide-react";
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
import { useToast } from "@/components/ui/toast";
import { workflowsService } from "@/services/workflows-service";
import type { WorkflowSummary } from "@/types/workflow";
import { formatTimestamp } from "@/utils/format";

function statusVariant(
  status: WorkflowSummary["status"]
): "default" | "success" | "warning" | "destructive" | "secondary" {
  switch (status) {
    case "approved":
    case "active":
      return "success";
    case "rejected":
      return "destructive";
    case "validated":
      return "default";
    default:
      return "warning";
  }
}

export default function WorkflowsPage() {
  const { notify } = useToast();
  const [workflows, setWorkflows] = useState<WorkflowSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadWorkflows = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await workflowsService.list();
      setWorkflows(res.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load workflows.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadWorkflows();
  }, [loadWorkflows]);

  async function handleDuplicate(id: string) {
    try {
      await workflowsService.duplicate(id);
      notify({ title: "Workflow duplicated into draft", tone: "success" });
      await loadWorkflows();
    } catch (err) {
      notify({
        title: err instanceof Error ? err.message : "Duplicate failed",
        tone: "error",
      });
    }
  }

  async function handleDelete(id: string) {
    try {
      await workflowsService.deleteById(id);
      notify({ title: "Workflow deleted", tone: "success" });
      await loadWorkflows();
    } catch (err) {
      notify({
        title: err instanceof Error ? err.message : "Delete failed",
        tone: "error",
      });
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Workflows"
        description="Review AI-generated workflow drafts, edit detected input variables, approve, and run via Playwright."
        actions={
          <Button variant="outline" size="sm" onClick={() => void loadWorkflows()}>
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
          title="Could not load workflows"
          message={error}
          onRetry={() => void loadWorkflows()}
        />
      ) : workflows.length === 0 ? (
        <EmptyState
          icon={GitBranch}
          title="No workflows generated yet"
          description="Open any saved recording and select Generate Workflow to run the Interpreter and Workflow Builder agents."
          action={
            <Button size="sm" asChild>
              <Link href="/recordings">Browse Recordings</Link>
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
                <TableHead>Version</TableHead>
                <TableHead>Structure</TableHead>
                <TableHead>Last Run</TableHead>
                <TableHead>Updated</TableHead>
                <TableHead className="text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {workflows.map((wf) => (
                <TableRow key={wf.id}>
                  <TableCell>
                    <Link
                      href={`/workflows/${encodeURIComponent(wf.id)}`}
                      className="font-medium text-ink-primary hover:text-accent-text hover:underline"
                    >
                      {wf.name}
                    </Link>
                    <div className="font-mono text-[11px] text-ink-muted">{wf.id}</div>
                  </TableCell>
                  <TableCell>
                    <Badge variant={statusVariant(wf.status)}>{wf.status}</Badge>
                  </TableCell>
                  <TableCell className="font-mono text-[12px] tabular-nums text-ink-secondary">
                    v{wf.version}
                    {wf.approved_version ? ` (approved v${wf.approved_version})` : ""}
                  </TableCell>
                  <TableCell className="font-mono text-[12px] tabular-nums text-ink-secondary">
                    {wf.step_count} steps · {wf.input_count} inputs · {wf.output_count} outputs
                  </TableCell>
                  <TableCell>
                    {wf.last_execution_id ? (
                      <Link
                        href={`/executions/${encodeURIComponent(wf.last_execution_id)}`}
                        className="font-mono text-[12px] text-accent-text hover:underline"
                      >
                        {wf.last_execution_status}
                      </Link>
                    ) : (
                      <span className="text-[12px] text-ink-muted">Never run</span>
                    )}
                  </TableCell>
                  <TableCell className="font-mono text-[12px] tabular-nums text-ink-muted">
                    {formatTimestamp(wf.updated_at)}
                  </TableCell>
                  <TableCell className="text-right">
                    <div className="inline-flex items-center gap-1">
                      <Button variant="ghost" size="sm" asChild>
                        <Link href={`/workflows/${encodeURIComponent(wf.id)}`}>
                          <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>Inspect</span>
                        </Link>
                      </Button>
                      <Button
                        variant="ghost"
                        size="icon"
                        aria-label={`Duplicate ${wf.name}`}
                        onClick={() => void handleDuplicate(wf.id)}
                      >
                        <Copy className="h-3.5 w-3.5" />
                      </Button>
                      <Button
                        variant="ghost"
                        size="icon"
                        aria-label={`Delete ${wf.name}`}
                        onClick={() => void handleDelete(wf.id)}
                      >
                        <Trash2 className="h-3.5 w-3.5 text-status-error" />
                      </Button>
                    </div>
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
