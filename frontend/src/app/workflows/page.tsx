"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  Copy,
  Eye,
  GitBranch,
  Play,
  RefreshCw,
  SearchX,
  Trash2,
} from "lucide-react";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { NewAutomationDialog } from "@/components/studio/new-automation-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { SearchInput } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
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
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");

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

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return workflows.filter((wf) => {
      if (statusFilter !== "all" && wf.status !== statusFilter) {
        return false;
      }
      if (!needle) return true;
      return (
        wf.name.toLowerCase().includes(needle) ||
        wf.description.toLowerCase().includes(needle) ||
        wf.id.toLowerCase().includes(needle)
      );
    });
  }, [query, statusFilter, workflows]);

  async function handleDuplicate(id: string) {
    try {
      await workflowsService.duplicate(id);
      notify({ title: "Automation duplicated into draft", tone: "success" });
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
      notify({ title: "Automation deleted", tone: "success" });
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
        description="Reusable browser automations built from your recordings. Review inputs, approve permissions, and run."
        meta={
          !loading ? (
            <Badge variant="secondary" className="tabular-nums">
              {workflows.length} total
            </Badge>
          ) : null
        }
        actions={
          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm" onClick={() => void loadWorkflows()}>
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Refresh</span>
            </Button>
            <NewAutomationDialog size="sm" />
          </div>
        }
      />

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-1 flex-wrap items-center gap-2.5">
          <SearchInput
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onClear={() => setQuery("")}
            placeholder="Search automations..."
            aria-label="Search workflows"
            className="w-full sm:w-72"
          />
          <Select
            aria-label="Filter by status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="w-full sm:w-44"
          >
            <option value="all">All statuses</option>
            <option value="approved">Approved</option>
            <option value="draft">Draft</option>
            <option value="rejected">Rejected</option>
          </Select>
        </div>
      </div>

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
          title="No automations yet"
          description="Record a browser demonstration or select an existing recording to build your first reusable automation."
          action={<NewAutomationDialog size="sm" />}
        />
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={SearchX}
          title="No matching automations"
          description="Try clearing your search or status filter."
          action={
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setQuery("");
                setStatusFilter("all");
              }}
            >
              Clear filters
            </Button>
          }
        />
      ) : (
        <div className="overflow-hidden rounded-panel border border-border bg-surface">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Automation</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Actions &amp; Inputs</TableHead>
                <TableHead>Last Run</TableHead>
                <TableHead>Updated</TableHead>
                <TableHead className="text-right">Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {filtered.map((wf) => {
                const isApproved = wf.status === "approved";
                return (
                  <TableRow key={wf.id}>
                    <TableCell className="max-w-md">
                      <Link
                        href={`/workflows/${encodeURIComponent(wf.id)}`}
                        className="font-medium text-ink-primary hover:text-accent-text hover:underline"
                      >
                        {wf.name}
                      </Link>
                      {wf.description ? (
                        <p className="truncate text-[12px] text-ink-secondary">
                          {wf.description}
                        </p>
                      ) : null}
                    </TableCell>
                    <TableCell>
                      <Badge variant={statusVariant(wf.status)}>{wf.status}</Badge>
                    </TableCell>
                    <TableCell className="text-[13px] tabular-nums text-ink-secondary">
                      {wf.step_count} steps · {wf.input_count}{" "}
                      {wf.input_count === 1 ? "input" : "inputs"}
                    </TableCell>
                    <TableCell>
                      {wf.last_execution_id ? (
                        <Link
                          href={`/executions/${encodeURIComponent(wf.last_execution_id)}`}
                          className="text-[12.5px] font-medium text-accent-text hover:underline"
                        >
                          {wf.last_execution_status}
                        </Link>
                      ) : (
                        <span className="text-[12px] text-ink-muted">Not run yet</span>
                      )}
                    </TableCell>
                    <TableCell className="text-[12px] tabular-nums text-ink-muted">
                      {formatTimestamp(wf.updated_at)}
                    </TableCell>
                    <TableCell className="text-right">
                      <div className="inline-flex items-center gap-1">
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
                        <Button
                          variant={isApproved ? "default" : "outline"}
                          size="sm"
                          asChild
                          className="ml-1"
                        >
                          <Link href={`/workflows/${encodeURIComponent(wf.id)}`}>
                            {isApproved ? (
                              <>
                                <Play className="h-3.5 w-3.5" aria-hidden="true" />
                                <span>Run</span>
                              </>
                            ) : (
                              <>
                                <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                                <span>Review</span>
                              </>
                            )}
                          </Link>
                        </Button>
                      </div>
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </div>
      )}
    </div>
  );
}
